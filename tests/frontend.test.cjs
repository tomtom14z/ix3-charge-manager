const {test}=require('node:test');
const assert=require('node:assert/strict');
const {JSDOM}=require('jsdom');
const vm=require('node:vm');
const fs=require('node:fs');
const source=fs.readFileSync(require('node:path').join(__dirname,'../custom_components/ix3_charge_manager/frontend/ix3-charge-card.js'),'utf8');
function fixture(extra={}){
  const {window}=new JSDOM('<html><body></body></html>');
  const context=vm.createContext({window,document:window.document,HTMLElement:window.HTMLElement,customElements:window.customElements,CustomEvent:window.CustomEvent,Intl,Date,console});
  vm.runInContext(source,context);
  const keys=['estimated_soc','eta_70','eta_80','eta_90','eta_100','target','reserve','mode','control','departure'];
  const entities=Object.fromEntries(keys.map(k=>[k,'test.'+k]));
  const state=(value,attributes={})=>({state:String(value),attributes});
  const states={
    'sensor.manager':state('observation',{charge_manager_entry_id:'car1',ui_entities:entities,estimate_valid:true,actual_charging:true}),
    'test.estimated_soc':state('62',{power_kw:7.4,measurement_age_minutes:7}),
    'test.target':state('80'),'test.reserve':state('40'),'test.mode':state('departure'),
    'test.control':state('off'),'test.departure':state('2026-12-29T06:30:00Z'),
    'test.eta_80':state('2026-12-28T21:05:00Z'),'test.eta_90':state('2026-12-28T22:15:00Z'),
    'test.eta_100':state('2026-12-28T23:40:00Z'),...extra,
  };
  const calls=[];
  const hass={states,config:{time_zone:'Europe/Paris'},callService:async(...args)=>{calls.push(args)}};
  const card=window.document.createElement('ix3-charge-card');
  card.setConfig({entity:'sensor.manager'});card.hass=hass;
  return {window,context,states,hass,card,calls,root:card.shadowRoot};
}

test('registers the card, editor and sidebar panel without dependencies',()=>{
  const f=fixture();
  assert.ok(f.window.customElements.get('ix3-charge-panel'));
  assert.equal(f.window.customCards[0].type,'ix3-charge-card');
  vm.runInContext(source,f.context);
  assert.equal(f.window.customCards.length,1);
});
test('the real estimate, full scale and three stair levels appear',()=>{
  const {root}=fixture();
  assert.equal(root.querySelector('[data-soc]').textContent,'62 %');
  assert.equal(root.querySelector('.fill').style.width,'62%');
  assert.equal(root.querySelector('.projection').style.width,'18%');
  const ticks=[...root.querySelectorAll('[data-pct]')];
  assert.deepEqual(ticks.map(t=>t.style.left),['80%','90%','100%']);
  assert.deepEqual(ticks.map(t=>t.style.getPropertyValue('--step')),['0px','34px','68px']);
  assert.deepEqual(ticks.map(t=>t.querySelector('.time').textContent),['22:05','23:15','00:40']);
});
test('colors the illustration only when actual charging is reported',()=>{
  const f=fixture();
  assert.ok(f.root.querySelector('.body').classList.contains('charging'));
  f.states['sensor.manager'].attributes.actual_charging=false;f.card.hass=f.hass;
  assert.ok(!f.root.querySelector('.body').classList.contains('charging'));
});
test('unknown and invalid estimates never turn into zero or invented ETAs',()=>{
  const f=fixture();
  f.states['sensor.manager'].attributes.estimate_valid=false;f.card.hass=f.hass;
  assert.equal(f.root.querySelector('[data-soc]').textContent,'—');
  assert.equal(f.root.querySelector('.track').getAttribute('aria-valuenow'),null);
  assert.deepEqual([...f.root.querySelectorAll('.time')].map(e=>e.textContent),['—','—','—']);
});
test('undefined SOC is unknown, but a legitimate 0% remains valid',()=>{
  const f=fixture();f.states['test.estimated_soc'].state='unavailable';f.card.hass=f.hass;
  assert.equal(f.root.querySelector('[data-soc]').textContent,'—');
  f.states['test.estimated_soc'].state='0';f.card.hass=f.hass;
  assert.equal(f.root.querySelector('[data-soc]').textContent,'0 %');
});
test('uses the entity registry map even after entity renaming',async()=>{
  const f=fixture();
  f.states['sensor.manager'].attributes.ui_entities.target='number.my_renamed_target';
  f.states['number.my_renamed_target']={state:'85',attributes:{}};f.card.hass=f.hass;
  await f.card._service('number','set_value','target',{value:90});
  assert.equal(f.calls[0][2].entity_id,'number.my_renamed_target');
  assert.equal(f.calls[0][2].value,90);
  assert.ok(!f.calls.some(c=>c[0]==='switch'));
});
test('control OFF keeps immediate/pause commands disabled',()=>{
  const f=fixture();
  assert.equal(f.root.querySelector('[data-action="pause"]').disabled,true);
  assert.equal(f.root.querySelector('[data-action="resume"]').disabled,true);
});
test('service failures remain visible and restore the controls',async()=>{
  const f=fixture();f.hass.callService=async()=>{throw new Error('Borne inaccessible')};
  await f.card._service('switch','turn_on','control',{});
  assert.equal(f.root.querySelector('.error').textContent,'Borne inaccessible');
  assert.equal(f.card._busy,false);
});
test('choosing a target cannot arm the controller',async()=>{
  const f=fixture();
  await f.card._service('number','set_value','target',{value:90});
  assert.equal(f.calls.length,1);assert.equal(f.calls[0][0],'number');
  assert.equal(f.states['test.control'].state,'off');
});
test('missing entry cannot borrow another car data',()=>{
  const f=fixture();f.card.setConfig({entry_id:'different-car'});
  assert.equal(f.root.querySelector('[data-soc]').textContent,'—');
  assert.equal(f.root.querySelector('[data-control="control"]').disabled,true);
});
test('marks reached milestones instead of giving a changing current time',()=>{
  const f=fixture();f.states['test.estimated_soc'].state='85';f.card.hass=f.hass;
  assert.equal(f.root.querySelector('[data-pct="80"] .time').textContent,'Atteint');
});
test('a predicted 99.5% is never rounded up to a completed 100%',()=>{
  const f=fixture();f.states['test.estimated_soc'].state='99.5';f.card.hass=f.hass;
  assert.equal(f.root.querySelector('[data-soc]').textContent,'99,5 %');
  assert.notEqual(f.root.querySelector('[data-pct="100"] .time').textContent,'Atteint');
});
test('departure uses Home Assistant timezone instead of browser timezone',()=>{
  const f=fixture();
  assert.equal(f.root.querySelector('[data-control="departure"]').value,'2026-12-29T07:30');
});
test('editor offers instances and emits config changes without YAML',()=>{
  const f=fixture();const editor=f.window.document.createElement('ix3-charge-card-editor');
  editor.setConfig({type:'custom:ix3-charge-card'});editor.hass=f.hass;
  const select=editor.shadowRoot.querySelector('select');
  assert.equal(select.options.length,2);
  let received;editor.addEventListener('config-changed',e=>received=e.detail.config);
  select.value='sensor.manager';select.dispatchEvent(new f.window.Event('change'));
  assert.equal(received.entity,'sensor.manager');
});
test('malicious friendly names are kept as text in the editor',()=>{
  const f=fixture();f.states['sensor.manager'].attributes.friendly_name='<img src=x onerror=alert(1)>';
  const editor=f.window.document.createElement('ix3-charge-card-editor');editor.setConfig({});editor.hass=f.hass;
  assert.equal(editor.shadowRoot.querySelectorAll('img').length,0);
});
