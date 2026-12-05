/* Bundled native custom elements: no CDN, API key or third-party dependencies. */
(() => {
  const VERSION = '0.2.0';
  const IMAGE = `/ix3_charge_manager/assets/ix3-charging.webp?v=${VERSION}`;
  const STATUS = {
    observation: 'Observation · pilotage désactivé', disconnected: 'Véhicule débranché',
    charging: 'Charge autorisée', charging_reserve: 'Charge de réserve autorisée',
    scheduled: 'Recharge programmée', target_reached: 'Cible atteinte',
    manual_pause: 'Pause demandée', departure_missing: 'Renseigner le départ',
    departure_expired: 'Heure de départ dépassée', target_unreachable: 'Objectif trop proche : départ à revoir',
    waiting_measurement: 'En attente d’une mesure BMW horodatée',
    measurement_too_old: 'Nouvelle mesure BMW nécessaire',
    measurement_timestamp_missing: 'Horodatage BMW à configurer',
    connection_unknown: 'Branchement inconnu', telemetry_stale: 'Données V2C trop anciennes',
    pause_unavailable: 'Commande V2C indisponible', invalid_meter: 'Mesure V2C invalide',
    meter_reset: 'Compteur réinitialisé · attente BMW', meter_jump: 'Compteur incohérent',
    telemetry_gap: 'Télémétrie interrompue · attente BMW', command_failed: 'Commande de borne non confirmée',
  };
  const validNumber = value => value !== null && value !== undefined && String(value).trim() !== '' && Number.isFinite(Number(value));
  const numberOf = state => validNumber(state?.state) ? Number(state.state) : null;
  function localInput(value, zone) {
    if (!value || !Number.isFinite(Date.parse(value))) return '';
    const parts = new Intl.DateTimeFormat('sv-SE', {timeZone: zone, year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit', hourCycle:'h23'}).formatToParts(new Date(value));
    const p = Object.fromEntries(parts.map(x => [x.type, x.value]));
    return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
  }
  function milestone(value, pct, soc, zone, now = new Date()) {
    if (soc !== null && soc >= pct) return {text:'Atteint', day:'', valid:true};
    if (!value || !Number.isFinite(Date.parse(value))) return {text:'—', day:'', valid:false};
    const when = new Date(value);
    const day = date => new Intl.DateTimeFormat('sv-SE', {timeZone:zone, year:'numeric', month:'2-digit', day:'2-digit'}).format(date);
    const tomorrow = new Date(Date.parse(day(now)+'T00:00:00Z') + 24*3600000).toISOString().slice(0,10);
    const suffix = day(when) === day(now) ? '' : day(when) === tomorrow ? 'demain' : new Intl.DateTimeFormat('fr-FR', {timeZone:zone, day:'2-digit', month:'2-digit'}).format(when);
    return {text:new Intl.DateTimeFormat('fr-FR', {timeZone:zone, hour:'2-digit', minute:'2-digit', hourCycle:'h23'}).format(when), day:suffix, valid:true};
  }
  const style = `
    :host{display:block;color:var(--primary-text-color,#182c39);font-family:var(--paper-font-body1_-_font-family,system-ui,sans-serif)}
    *{box-sizing:border-box}[hidden]{display:none!important}ha-card{display:block;background:var(--ha-card-background,var(--card-background-color,#fff));border-radius:var(--ha-card-border-radius,20px);overflow:hidden}
    .body{padding:22px;container-type:inline-size}.top{display:flex;align-items:center;justify-content:space-between;gap:12px}.title{font-size:18px;font-weight:500}.version{font-size:11px;color:var(--secondary-text-color,#647785)}
    .state{margin-top:16px;display:flex;align-items:center;gap:7px;font-size:13px;color:var(--secondary-text-color,#647785)}.dot{width:7px;height:7px;border-radius:50%;background:var(--secondary-text-color,#647785)}.charging .dot{background:#45c99d}
    .visual{margin:8px 0 2px;display:flex;justify-content:center}.visual img{display:block;width:100%;max-width:500px;max-height:220px;aspect-ratio:3/2;object-fit:contain;filter:grayscale(1);opacity:.82}.charging .visual img{filter:none;opacity:1}
    .reading{display:flex;align-items:baseline;gap:10px;font-variant-numeric:tabular-nums}.value{font-size:42px;font-weight:500;letter-spacing:-1.5px}.muted{color:var(--secondary-text-color,#647785);font-size:12px}.details{font-size:12px;color:var(--secondary-text-color,#647785);margin-top:4px}
    .timeline{position:relative;margin:52px 25px 140px;height:16px;font-variant-numeric:tabular-nums}.track{position:absolute;inset:0;background:var(--divider-color,#dce5eb);border-radius:8px;overflow:hidden}.fill{height:100%;background:var(--primary-color,#1688c9);position:absolute;left:0;top:0;width:0}.projection{height:100%;background:color-mix(in srgb,var(--primary-color,#1688c9) 22%,var(--card-background-color,#fff));position:absolute;left:0;top:0;width:0}
    .tick{position:absolute;top:-7px;height:30px;width:2px;transform:translateX(-1px);background:var(--secondary-text-color,#748b99)}.tick.active{background:var(--primary-color,#1688c9);width:3px}.percent,.time,.day{position:absolute;left:50%;transform:translateX(-50%);white-space:nowrap;font-weight:500}.percent{bottom:38px;font-size:13px}.time{top:calc(40px + var(--step));font-size:14px;letter-spacing:-.3px}.day{top:calc(60px + var(--step));font-size:11px;font-weight:400;color:var(--secondary-text-color,#647785)}.tick::after{content:'';position:absolute;left:50%;top:30px;width:1px;height:var(--stem);background:currentColor;opacity:.5}.active .percent,.active .time{color:var(--primary-color,#1688c9)}.zero{position:absolute;top:30px;left:0;color:var(--secondary-text-color,#647785);font-size:11px}
    .context{font-size:12px;color:var(--secondary-text-color,#647785);margin-bottom:16px}.controls{display:grid;grid-template-columns:1fr 1fr;gap:14px}.control{display:flex;flex-direction:column;gap:7px;font-size:12px;color:var(--secondary-text-color,#647785)}input,select,button{font:inherit;font-size:16px;min-height:44px;border:1px solid var(--divider-color,#dce5eb);border-radius:9px;background:var(--ha-card-background,var(--card-background-color,#fff));color:var(--primary-text-color,#182c39);padding:8px;max-width:100%;min-width:0}button{cursor:pointer}button:disabled,select:disabled,input:disabled{opacity:.55;cursor:default}.departure{grid-column:1/-1}.arm{grid-column:1/-1;display:flex;gap:10px;align-items:center;font-size:13px}.arm input{width:22px;min-height:22px;accent-color:var(--primary-color,#1688c9)}.arm span{flex:1}.buttons{grid-column:1/-1;display:grid;grid-template-columns:1fr 1fr;gap:10px}.helper{grid-column:1/-1;font-size:11px;color:var(--secondary-text-color,#647785)}.error{color:var(--error-color,#b52c31);font-size:13px;margin-top:12px}.error:empty{display:none}.missing{padding:16px;background:var(--secondary-background-color,#f3f6f8);border-radius:12px;font-size:13px;margin:12px 0}.missing[hidden]{display:none}
    @container(max-width:350px){.percent{font-size:11px;letter-spacing:-.3px}.time{font-size:13px}.controls{grid-template-columns:1fr}.control,.arm,.buttons,.helper{grid-column:1/-1}.timeline{margin-left:22px;margin-right:22px}}
  `;

  class IX3ChargeCard extends HTMLElement {
    constructor(){
      super(); this.attachShadow({mode:'open'}); this._busy=false;
      this.shadowRoot.innerHTML = `<style>${style}</style><ha-card><div class="body">
        <div class="top"><span class="title">BMW iX3</span><span class="version">Recharge</span></div>
        <div class="state"><span class="dot"></span><span data-state>En attente des données</span></div>
        <div class="visual"><img src="${IMAGE}" alt="BMW iX3 bleu nuit branchée à une borne V2C, câble vert pendant la charge" loading="lazy"></div>
        <div class="reading"><span class="value" data-soc>—</span><span class="muted" data-soc-kind>estimés</span></div>
        <div class="details" data-details></div><div class="missing" data-missing hidden></div>
        <div class="timeline"><div class="track" role="progressbar" aria-label="Batterie estimée" aria-valuemin="0" aria-valuemax="100"><div class="projection"></div><div class="fill"></div></div><span class="zero">0 %</span>
        ${[80,90,100].map((p,i)=>`<div class="tick" data-pct="${p}" style="left:${p}%;--step:${i*34}px;--stem:${i*34}px"><span class="percent">${p}%</span><span class="time">—</span><span class="day"></span></div>`).join('')}</div>
        <div class="context" data-context></div>
        <div class="controls">
          <label class="control">Cible de charge (%)<input data-control="target" type="number" min="10" max="100" step="1" inputmode="numeric"></label>
          <label class="control">Mode<select data-control="mode"><option value="immediate">Immédiate</option><option value="departure">Prête au départ</option><option value="paused">En pause</option></select></label>
          <label class="control departure" data-departure-label>Départ<input data-control="departure" type="datetime-local"></label>
          <label class="control" data-reserve-label>Réserve immédiate (%)<input data-control="reserve" type="number" min="10" max="90" step="1" inputmode="numeric"></label>
          <label class="arm"><input data-control="control" type="checkbox"><span data-arm-label>Pilotage désactivé · observation</span></label>
          <div class="buttons"><button data-action="resume" type="button">Charger maintenant</button><button data-action="pause" type="button">Mettre en pause</button></div>
          <div class="helper" data-helper></div>
        </div><div class="error" role="alert"></div>
      </div></ha-card>`;
      this.shadowRoot.querySelectorAll('[data-control]').forEach(input=>input.addEventListener('change',()=>this._change(input)));
      this.shadowRoot.querySelector('[data-action="resume"]').addEventListener('click',()=>this._service('select','select_option','mode',{option:'immediate'}));
      this.shadowRoot.querySelector('[data-action="pause"]').addEventListener('click',()=>this._service('select','select_option','mode',{option:'paused'}));
    }
    static getStubConfig(hass){
      const entity=Object.keys(hass?.states||{}).find(id=>hass.states[id].attributes?.charge_manager_entry_id);
      return entity ? {entity} : {};
    }
    static getConfigElement(){return document.createElement('ix3-charge-card-editor');}
    getCardSize(){return 10;}
    getGridOptions(){return {columns:12,rows:'auto',min_columns:6};}
    setConfig(config){this._config={...config};this._render();}
    set hass(hass){this._hass=hass;this._render();}
    _status(){
      const states=this._hass?.states||{};
      if(this._config?.entity)return states[this._config.entity]||null;
      const candidates=Object.values(states).filter(s=>s.attributes?.charge_manager_entry_id);
      if(this._config?.entry_id)return candidates.find(s=>s.attributes.charge_manager_entry_id===this._config.entry_id)||null;
      return candidates.length===1 ? candidates[0] : null;
    }
    _text(selector,value){this.shadowRoot.querySelector(selector).textContent=value;}
    _render(){
      if(!this._hass||!this._config)return;
      const status=this._status(),missing=this.shadowRoot.querySelector('[data-missing]');
      this._entities=status?.attributes?.ui_entities||{};
      const get=key=>this._hass.states[this._entities[key]], attributes=status?.attributes||{};
      const zone=this._hass.config?.time_zone||Intl.DateTimeFormat().resolvedOptions().timeZone;
      const valid=!!attributes.estimate_valid;
      const soc=valid ? numberOf(get('estimated_soc')) : null;
      const target=numberOf(get('target'));
      const power=get('estimated_soc')?.attributes?.power_kw;
      const enabled=get('control')?.state==='on';
      const mode=get('mode')?.state;
      this.shadowRoot.querySelector('.body').classList.toggle('charging',attributes.actual_charging===true);
      const reason=attributes.fault && attributes.fault!=='disconnected' ? STATUS[attributes.fault] : null;
      this._text('[data-state]',!status?'Superviseur non trouvé':reason||STATUS[status.state]||'État indisponible');
      this._text('[data-soc]',soc===null?'—':`${soc.toLocaleString('fr-FR',{maximumFractionDigits:1})} %`);
      this._text('[data-soc-kind]',soc===null?'mesure en attente':'estimés');
      const age=get('estimated_soc')?.attributes?.measurement_age_minutes;
      this._text('[data-details]',`${validNumber(power)?Number(power).toLocaleString('fr-FR',{maximumFractionDigits:1})+' kW':''}${validNumber(age)?' · mesure BMW il y a '+Math.max(0,Math.round(Number(age)))+' min':''}`.replace(/^ · /,''));
      missing.hidden=!!status;
      missing.textContent=this._config?.entry_id?'Cette instance n’est plus disponible.':'Configurer l’intégration iX3 Charge Manager ou choisir son capteur État dans l’éditeur de carte.';
      const bar=this.shadowRoot.querySelector('.track');
      if(soc===null)bar.removeAttribute('aria-valuenow');else bar.setAttribute('aria-valuenow',String(soc));
      this.shadowRoot.querySelector('.fill').style.width=`${soc===null?0:Math.max(0,Math.min(100,soc))}%`;
      const projection=this.shadowRoot.querySelector('.projection');
      projection.style.left=`${soc??0}%`;projection.style.width=`${soc!==null&&target!==null?Math.max(0,target-soc):0}%`;
      this.shadowRoot.querySelectorAll('[data-pct]').forEach(tick=>{
        const pct=Number(tick.dataset.pct);
        tick.classList.toggle('active',pct===target);
        const estimate=valid&&soc!==null?milestone(get(`eta_${pct}`)?.state,pct,soc,zone):{text:'—',day:''};
        tick.querySelector('.time').textContent=estimate.text;
        tick.querySelector('.day').textContent=estimate.day;
      });
      this._text('[data-context]',mode==='paused'?'Heures estimées : si reprise maintenant.':!enabled?'Heures estimées en observation : si la charge se poursuit.':'Horaires estimés · paliers au-delà de la cible : si la charge se poursuit.');
      this._text('[data-arm-label]',enabled?'Pilotage actif':'Pilotage désactivé · observation');
      this._text('[data-helper]',enabled?'Le superviseur commande la pause V2C ; les protections et le délestage restent gérés par la borne.':'Activer le pilotage autorise les commandes selon le mode choisi. Le désactiver laisse la borne dans son dernier état.');
      const values={target:target??'',reserve:numberOf(get('reserve'))??'',mode:mode||'immediate',departure:localInput(get('departure')?.state,zone)};
      this.shadowRoot.querySelectorAll('[data-control]').forEach(input=>{
        const key=input.dataset.control;input.disabled=this._busy||!this._entities[key]||!get(key)||get(key).state==='unavailable';
        if(input.type==='checkbox')input.checked=enabled;
        else if(this.shadowRoot.activeElement!==input)input.value=values[key];
      });
      this.shadowRoot.querySelector('[data-departure-label]').hidden=mode!=='departure';
      this.shadowRoot.querySelector('[data-reserve-label]').hidden=mode!=='departure';
      this.shadowRoot.querySelectorAll('[data-action]').forEach(button=>button.disabled=this._busy||!enabled||!this._entities.mode);
    }
    async _change(input){
      const key=input.dataset.control;
      if(key==='control')return this._service('switch',input.checked?'turn_on':'turn_off',key,{});
      if(key==='mode')return this._service('select','select_option',key,{option:input.value});
      if(key==='departure'){
        if(!input.value)return this._showError('Choisir une date et une heure de départ.');
        return this._service('datetime','set_value',key,{datetime:input.value});
      }
      if(!input.checkValidity()||!validNumber(input.value))return this._showError('Valeur de pourcentage invalide.');
      return this._service('number','set_value',key,{value:Number(input.value)});
    }
    _showError(message){this._text('.error',message);this._render();}
    async _service(domain,action,key,data){
      if(this._busy||!this._entities[key])return;
      this._busy=true;this._text('.error','');this._render();
      try{await this._hass.callService(domain,action,{...data,entity_id:this._entities[key]});}
      catch(error){this._text('.error',error?.message||'La commande a échoué. Vérifier Home Assistant et la borne.');}
      finally{this._busy=false;this._render();}
    }
  }

  class IX3ChargeCardEditor extends HTMLElement {
    setConfig(config){this._config={...config};this._render();}
    set hass(hass){this._hass=hass;this._render();}
    _render(){
      if(!this._config||!this._hass)return;
      if(!this.shadowRoot)this.attachShadow({mode:'open'});
      this.shadowRoot.innerHTML='<label>Superviseur iX3 <select aria-label="Superviseur iX3" style="font:inherit;min-height:44px;width:100%;margin-top:8px"></select></label>';
      const select=this.shadowRoot.querySelector('select');
      const empty=document.createElement('option');empty.value='';empty.textContent='Choisir le superviseur';select.append(empty);
      Object.entries(this._hass.states).filter(([,s])=>s.attributes?.charge_manager_entry_id).forEach(([id,s])=>{
        const option=document.createElement('option');option.value=id;option.textContent=s.attributes.friendly_name||id;select.append(option);
      });
      select.value=this._config.entity||'';
      select.addEventListener('change',()=>{
        this._config={...this._config,entity:select.value};
        delete this._config.entry_id;
        this.dispatchEvent(new CustomEvent('config-changed',{detail:{config:this._config},bubbles:true,composed:true}));
      });
    }
  }

  class IX3ChargePanel extends HTMLElement {
    constructor(){super();this.attachShadow({mode:'open'});this.shadowRoot.innerHTML='<style>:host{display:block;background:var(--primary-background-color);min-height:100%}.toolbar{display:flex;align-items:center;gap:12px;padding:8px 16px;color:var(--primary-text-color);font-family:system-ui}.toolbar button{min-width:44px;min-height:44px;background:transparent;color:inherit;border:0;font:inherit}.content{max-width:620px;margin:auto;padding:16px}</style><div class="toolbar"><button type="button" aria-label="Ouvrir le menu">☰</button><span>iX3 Recharge</span></div><div class="content"><ix3-charge-card></ix3-charge-card></div>';this.shadowRoot.querySelector('button').addEventListener('click',()=>this.dispatchEvent(new CustomEvent('hass-toggle-menu',{bubbles:true,composed:true})));}
    set panel(panel){this._panel=panel;this._update();}
    set hass(hass){this._hass=hass;this._update();}
    _update(){if(!this._panel||!this._hass)return;const card=this.shadowRoot.querySelector('ix3-charge-card');card.setConfig({entry_id:this._panel.config.entry_id});card.hass=this._hass;}
  }
  if(!customElements.get('ix3-charge-card'))customElements.define('ix3-charge-card',IX3ChargeCard);
  if(!customElements.get('ix3-charge-card-editor'))customElements.define('ix3-charge-card-editor',IX3ChargeCardEditor);
  if(!customElements.get('ix3-charge-panel'))customElements.define('ix3-charge-panel',IX3ChargePanel);
  window.customCards=window.customCards||[];
  if(!window.customCards.some(card=>card.type==='ix3-charge-card'))window.customCards.push({type:'ix3-charge-card',name:'iX3 Recharge',description:'BMW et V2C : illustration, batterie et horaires en escalier',preview:true});
})();
