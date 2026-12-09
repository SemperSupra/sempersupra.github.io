/* BrowserParity public-safe reachability and interaction census.
 * Manual, opt-in and evidence-graded. No credentials, persistent state or telemetry.
 */
(function (global) {
  'use strict';

  const SCHEMA = 'browserparity.reachability/v3';
  const GITHUB_CORS_URL = 'https://api.github.com/zen';
  // Public entry points only; all DoD/DAF targets are OPERATOR_REPORTED manual checks.
  // No fetch/ping/scanning of any managed service from this public-origin SPA.
  const PUBLIC_TARGETS = Object.freeze([
    {id: 'github', name: 'GitHub', url: 'https://github.com/'},
    {id: 'github-editor', name: 'GitHub web editor', url: 'https://github.dev/'},
    {id: 'gmail', name: 'Gmail', url: 'https://mail.google.com/'},
    {id: 'colab', name: 'Google Colab', url: 'https://colab.research.google.com/'},
    {id: 'kaggle', name: 'Kaggle', url: 'https://www.kaggle.com/'},
    {id: 'cloudflare', name: 'Cloudflare dashboard', url: 'https://dash.cloudflare.com/'},
    {id: 'example', name: 'Example.com (public control)', url: 'https://example.com/'},
    {id: 'google-calendar', name: 'Google Calendar', url: 'https://calendar.google.com/'},
    {id: 'vscode-web', name: 'VS Code for the Web', url: 'https://vscode.dev/'},
    {id: 'google-jules', name: 'Google Jules', url: 'https://jules.google.com/'},
    {id: 'apps-script', name: 'Google Apps Script', url: 'https://script.google.com/'}
  ].map(t => Object.freeze({...t, group:'public'})));
  const WORK_TARGETS = Object.freeze([
    {id:'dod365-portal', name:'DoD365 — apps portal', url:'https://portal.apps.mil/'},
    {id:'dod365-webmail', name:'DoD365 — webmail', url:'https://webmail.apps.mil/'},
    {id:'dod365-teams', name:'DoD365 — Teams', url:'https://dod.teams.microsoft.us/'},
    {id:'dod365-sharepoint', name:'DoD365 — SharePoint (work tenant)', url:null},
    {id:'dod365-planner', name:'DoD365 — Planner (work tenant)', url:null},
    {id:'dod365-powerapps', name:'DoD365 — Power Apps (work tenant)', url:null},
    {id:'dod365-powerapps-player', name:'DoD365 — Power Apps player (DoD cloud)', url:'https://play.apps.appsplatform.us/'},
    {id:'dod365-powerapps-maker', name:'DoD365 — Power Apps maker (DoD cloud)', url:'https://make.apps.appsplatform.us/'},
    {id:'dod365-powerautomate', name:'DoD365 — Power Automate designer (DoD cloud)', url:'https://make.powerautomate.appsplatform.us/'},
    {id:'dod365-powerbi', name:'DoD365 — Power BI (DoD cloud)', url:'https://app.mil.powerbigov.us/'},
    {id:'dod365-app-catalog', name:'DoD365 — official application catalog', url:'https://www.ohome.apps.mil/apps'},
    {id:'dod365-dataverse', name:'DoD365 — Dataverse (approved tenant bookmark)', url:null},
    {id:'dod365-powerbi-workspace', name:'DoD365 — Power BI workspace/report (approved bookmark)', url:null},
    {id:'dod365-powerplatform-admin', name:'DoD365 — Power Platform administration (approved bookmark)', url:null},
    {id:'nipr-work-webui', name:'Other approved NIPR WebUI (approved bookmark)', url:null},
    {id:'myvector', name:'MyVector', url:'https://myvector.us.af.mil/myvector/Home'},
    {id:'myfss', name:'myFSS', url:'https://myfss.us.af.mil/'},
    {id:'leaveweb', name:'LeaveWeb', url:'https://leave.af.mil/'},
    {id:'mhsgenesis', name:'MHS GENESIS Patient Portal', url:'https://my.mhsgenesis.health.mil/'},
    {id:'myimr', name:'MyIMR / ASIMS', url:'https://asimsimr.health.mil/imr/MyIMR.aspx'},
    {id:'advana', name:'ADVANA', url:'https://advana.data.mil/'},
    {id:'genai-mil', name:'GenAI.mil', url:'https://genai.mil/'},
    {id:'asksage', name:'Ask Sage (approved work tenant)', url:null},
    {id:'dod-safe', name:'DoD SAFE — unclassified file exchange (no uploads in census)', url:'https://safe.apps.mil/'},
    {id:'dodiis-dots', name:'DoDIIS DOTS — one-way cross-domain transfer (no uploads in census)', url:'https://dots.dodiis.mil/webtransfer/#/'}
  ].map(t => Object.freeze({...t, group:'work'})));
  const TARGETS = Object.freeze([...PUBLIC_TARGETS, ...WORK_TARGETS]);
  // These are OPERATOR-REPORTED hypotheses, NOT verified NIPR-only classifications.
  const RESTRICTED_CANDIDATES = Object.freeze([
    'genai-mil','dod365-powerapps','dod365-powerapps-player','dod365-powerapps-maker',
    'dod365-powerautomate','dod365-powerbi','dod365-powerbi-workspace',
    'dod365-dataverse','dod365-powerplatform-admin','nipr-work-webui','dodiis-dots'
  ]);
  const CONTEXTS = Object.freeze(['UNSPECIFIED','OPEN_INTERNET','MENLO_WORKSTATION','DIRECT_NIPR']);
  const NAV = Object.freeze(['UNKNOWN', 'REACHABLE', 'BLOCKED', 'INCONCLUSIVE']);
  const INTERACTION = Object.freeze(['NOT_TESTED', 'WORKS', 'FAILS', 'INCONCLUSIVE']);
  const I18N = Object.freeze({
    en: {
      title: 'Reachability and interaction census',
      cautionShort: "Manual checks only. No credentials, uploads or work-data export.",
      contextShort: "Browser context",
      workShort: "Work sites",
      sitesShort: "Public sites",
      guideTitle: "How it works and safety details",
      workGuideTitle: "Work-site instructions",
      intro: 'Public-site, operator-confirmed navigation tests. A link click does not prove a site loaded. Only you can assess a separate site’s interface.',
      caution: 'Use only where permitted. Opening a site may reuse your existing login on that site. No account data is read, and results stay in this page. Do not transfer work-browser results outside your organization without authorization.',
      localTitle: 'Explicit local and CORS checks',
      localHelp: 'No requests run automatically. The CORS test contacts only the public, unauthenticated GitHub REST API after you click it. A CORS/network error is inconclusive, not proof of blocking.',
      localButton: 'Test same-origin fixture',
      apiButton: 'Test public GitHub API (CORS)',
      sitesTitle: 'Manual site observations',
      sitesHelp: 'Open one site at a time, return here, and record what you actually observed. Do not edit or submit account data merely to test interaction.',
      workTitle: 'DoD / DAF work applications — manual observation only',
      workHelp: 'Only use these links where permitted. The census NEVER fetches work-system URLs or inspects authentication. For tenant-specific sites, use your approved bookmark; record only navigation and basic UI behavior, not account, CUI or medical details. Results remain local and should not be transferred without approval. DoD SAFE is for unclassified information; DOTS is an authorized one-way cross-domain transfer service. Do not upload or transfer any files as part of this census.',
      contextTitle: 'Network and presentation context (manual selection)',
      contextHelp: 'Record observations separately for each authorized browser context. Switching context never tests or accesses a site. NIPR-required is only a hypothesis until independently established; a failed connection can also mean authentication or browser policy.',
      UNSPECIFIED: 'Not specified', OPEN_INTERNET: 'Authorized Internet browser', MENLO_WORKSTATION: 'Menlo on work computer', DIRECT_NIPR: 'Authorized direct NIPR browser',
      restrictedHint: 'Reported NIPR / conditional-access candidate — NOT verified',
      markBookmark: 'I opened it from an approved bookmark',
      open: 'Open site', navigation: 'Could you load the site?', interaction: 'Could you use its basic interface?', report: 'Local, unsent JSON report',
      UNKNOWN: 'Not assessed', REACHABLE: 'Loaded', BLOCKED: 'Blocked / failed to load', INCONCLUSIVE: 'Unsure',
      NOT_TESTED: 'Not tested', WORKS: 'UI responded', FAILS: 'UI did not respond',
      NOT_RUN: 'Not run', PASS: 'Verified response', UNAVAILABLE: 'API unavailable', HTTP_RESPONSE_NOT_OK: 'HTTP response (non-2xx)', CORS_READABLE: 'Readable CORS response',
      attempted: 'Link opened or attempted; outcome unverified', pending: 'No navigation attempt recorded'
    },
    de: {
      title: 'Erreichbarkeits- und Interaktionsprüfung',
      cautionShort: "Nur manuelle Tests. Keine Zugangsdaten, Uploads oder Weitergabe von Dienstdaten.",
      contextShort: "Browserkontext",
      workShort: "Dienstseiten",
      sitesShort: "Öffentliche Seiten",
      guideTitle: "Hinweise und Sicherheitsregeln",
      workGuideTitle: "Hinweise zu Dienstseiten",
      intro: 'Manuell bestätigte Navigation zu öffentlichen Websites. Das Anklicken eines Links beweist nicht, dass die Seite geladen wurde.',
      caution: 'Nur verwenden, soweit erlaubt. Externe Websites können bereits bestehende Anmeldungen nutzen. Keine Kontodaten werden gelesen oder Ergebnisse versendet. Daten aus Arbeitsbrowsern nicht ohne Genehmigung weitergeben.',
      localTitle: 'Lokale und CORS-Prüfungen auf Klick',
      localHelp: 'Keine automatischen Anfragen. Der CORS-Test kontaktiert erst nach Klick die öffentliche, nicht authentifizierte GitHub-REST-API. Fehler sind unklar, kein Beweis einer Sperre.',
      localButton: 'Datei derselben Herkunft prüfen', apiButton: 'Öffentliche GitHub-API prüfen (CORS)',
      sitesTitle: 'Manuelle Website-Beobachtungen', sitesHelp: 'Jeweils eine Website öffnen, zurückkehren und das tatsächlich Beobachtete erfassen. Keine Kontodaten nur zu Testzwecken ändern.',
      workTitle: 'DoD-/DAF-Dienstanwendungen – nur manuelle Beobachtung',
      workHelp: 'Nur soweit erlaubt öffnen. Diese Seite stellt keine Anfragen an Dienstanwendungen und prüft keine Anmeldung. Mandantenspezifische Anwendungen über genehmigte Lesezeichen öffnen. Nur Navigation/Bedienbarkeit beurteilen; keine Konto-, CUI- oder Gesundheitsdaten erfassen oder ohne Genehmigung weitergeben. DoD SAFE nur für nicht eingestufte Informationen; DOTS nur für genehmigte Einwegübertragung zwischen Sicherheitsdomänen. Bei diesem Test keine Dateien hochladen oder übertragen.',
      contextTitle: 'Netz- und Browserkontext (manuelle Auswahl)',
      contextHelp: 'Beobachtungen je genehmigtem Browserkontext getrennt erfassen. Der Wechsel führt keine Netzwerkanfrage aus. NIPR-Abhängigkeit ist unbestätigt; Fehler können auch durch Anmeldung oder Richtlinien entstehen.',
      UNSPECIFIED: 'Nicht angegeben', OPEN_INTERNET: 'Genehmigter Internetbrowser', MENLO_WORKSTATION: 'Menlo auf dem Dienstrechner', DIRECT_NIPR: 'Genehmigter direkter NIPR-Browser',
      restrictedHint: 'NIPR- / Zugangsrichtlinien-Kandidat (nicht bestätigt)',
      markBookmark: 'Über ein genehmigtes Lesezeichen geöffnet',
      open: 'Website öffnen', navigation: 'Wurde die Website geladen?', interaction: 'War die Oberfläche bedienbar?', report: 'Lokaler, nicht versendeter JSON-Bericht',
      UNKNOWN: 'Nicht geprüft', REACHABLE: 'Geladen', BLOCKED: 'Blockiert / nicht geladen', INCONCLUSIVE: 'Unklar',
      NOT_TESTED: 'Nicht getestet', WORKS: 'Bedienung funktioniert', FAILS: 'Bedienung fehlgeschlagen',
      NOT_RUN: 'Nicht ausgeführt', PASS: 'Antwort verifiziert', UNAVAILABLE: 'API nicht verfügbar', HTTP_RESPONSE_NOT_OK: 'HTTP-Antwort (kein 2xx)', CORS_READABLE: 'Lesbare CORS-Antwort',
      attempted: 'Link-Aufruf versucht; Ergebnis ungeprüft', pending: 'Noch kein Öffnungsversuch'
    },
    th: {
      title: 'ตรวจสอบการเข้าถึงและการโต้ตอบเว็บไซต์',
      cautionShort: "ทดสอบด้วยตนเองเท่านั้น ห้ามใส่ข้อมูลเข้าระบบ อัปโหลด หรือส่งข้อมูลที่ทำงานออกไป",
      contextShort: "บริบทเบราว์เซอร์",
      workShort: "เว็บไซต์งาน",
      sitesShort: "เว็บไซต์สาธารณะ",
      guideTitle: "คำแนะนำและข้อควรระวัง",
      workGuideTitle: "คำแนะนำสำหรับเว็บไซต์งาน",
      intro: 'ทดสอบการเปิดเว็บไซต์สาธารณะโดยให้ผู้ใช้ยืนยัน การกดลิงก์ไม่ได้ยืนยันว่าเว็บไซต์โหลดสำเร็จ',
      caution: 'ใช้เฉพาะเมื่อได้รับอนุญาต เว็บไซต์ภายนอกอาจใช้การเข้าสู่ระบบเดิม ไม่มีการอ่านข้อมูลบัญชีหรือส่งผลลัพธ์ออกไป ห้ามส่งข้อมูลจากเบราว์เซอร์ที่ทำงานโดยไม่ได้รับอนุญาต',
      localTitle: 'ทดสอบภายในเว็บไซต์และ CORS เมื่อกดปุ่ม',
      localHelp: 'ไม่มีการส่งคำขออัตโนมัติ การทดสอบ CORS จะติดต่อ GitHub REST API สาธารณะหลังจากกดปุ่ม ข้อผิดพลาดไม่ได้พิสูจน์ว่าเว็บไซต์ถูกบล็อก',
      localButton: 'ทดสอบไฟล์ต้นทางเดียวกัน', apiButton: 'ทดสอบ GitHub API สาธารณะ (CORS)',
      sitesTitle: 'บันทึกผลการเปิดเว็บไซต์ด้วยตนเอง', sitesHelp: 'เปิดครั้งละเว็บไซต์ จากนั้นกลับมาบันทึกสิ่งที่พบจริง ไม่ต้องแก้ไขข้อมูลบัญชีเพื่อทดสอบ',
      workTitle: 'เว็บไซต์งาน DoD / DAF — บันทึกผลด้วยตนเองเท่านั้น',
      workHelp: 'เปิดเฉพาะเมื่อได้รับอนุญาต หน้านี้ไม่ส่งคำขอไปยังเว็บไซต์งานและไม่ตรวจสอบบัญชี ใช้บุ๊กมาร์กที่ได้รับอนุมัติสำหรับเว็บไซต์เฉพาะหน่วยงาน บันทึกเพียงการเปิดและการใช้งานพื้นฐาน ห้ามบันทึกข้อมูลบัญชี CUI หรือข้อมูลสุขภาพ และห้ามส่งผลออกไปโดยไม่ได้รับอนุญาต DoD SAFE ใช้สำหรับข้อมูลที่ไม่จัดชั้นความลับ และ DOTS เป็นบริการโอนข้ามโดเมนทางเดียวที่ต้องได้รับอนุญาต ห้ามอัปโหลดหรือโอนไฟล์เป็นส่วนหนึ่งของการตรวจสอบนี้',
      contextTitle: 'บริบทเครือข่ายและเบราว์เซอร์ (เลือกด้วยตนเอง)',
      contextHelp: 'บันทึกผลแยกตามเบราว์เซอร์ที่ได้รับอนุญาต การสลับบริบทไม่เรียกเว็บไซต์อื่น เงื่อนไข NIPR เป็นเพียงข้อสันนิษฐาน ข้อผิดพลาดอาจเกิดจากการเข้าสู่ระบบหรือนโยบาย',
      UNSPECIFIED: 'ไม่ระบุ', OPEN_INTERNET: 'เบราว์เซอร์อินเทอร์เน็ตที่อนุญาต', MENLO_WORKSTATION: 'Menlo บนเครื่องทำงาน', DIRECT_NIPR: 'เบราว์เซอร์ NIPR ที่อนุญาต',
      restrictedHint: 'คาดว่าอาจจำกัด NIPR / สิทธิ์เข้าถึง (ยังไม่ยืนยัน)',
      markBookmark: 'เปิดผ่านบุ๊กมาร์กที่ได้รับอนุญาตแล้ว',
      open: 'เปิดเว็บไซต์', navigation: 'เว็บไซต์โหลดได้หรือไม่?', interaction: 'ใช้งานส่วนติดต่อได้หรือไม่?', report: 'รายงาน JSON ภายในหน้านี้ ไม่ส่งออก',
      UNKNOWN: 'ยังไม่ตรวจสอบ', REACHABLE: 'โหลดได้', BLOCKED: 'ถูกบล็อก / โหลดไม่ได้', INCONCLUSIVE: 'ไม่แน่ใจ',
      NOT_TESTED: 'ยังไม่ทดสอบ', WORKS: 'โต้ตอบได้', FAILS: 'โต้ตอบไม่ได้',
      NOT_RUN: 'ยังไม่รัน', PASS: 'ตรวจสอบการตอบกลับแล้ว', UNAVAILABLE: 'ไม่มี API', HTTP_RESPONSE_NOT_OK: 'มี HTTP ตอบกลับ (ไม่ใช่ 2xx)', CORS_READABLE: 'อ่านการตอบกลับ CORS ได้',
      attempted: 'พยายามเปิดลิงก์แล้ว ยังไม่ยืนยันผล', pending: 'ยังไม่พยายามเปิดลิงก์'
    }
  });

  const emptyObservation = () => ({openAttempted: false, navigation: 'UNKNOWN', interaction: 'NOT_TESTED'});
  function makeState() {
    const sites = Object.create(null);
    for (const t of TARGETS) sites[t.id] = {...emptyObservation(), contexts:Object.create(null)};
    return {sites, context:'UNSPECIFIED', sameOrigin: {status:'NOT_RUN'}, corsGithub: {status:'NOT_RUN'}};
  }
  function requireSite(state, id) {
    if (!Object.hasOwn(state.sites, id)) throw new RangeError('site not in public allowlist');
    return state.sites[id];
  }
  function changeContext(state, next) {
    if (!CONTEXTS.includes(next)) throw new RangeError('context');
    if (state.context === next) return;
    for (const t of TARGETS) {
      const site=requireSite(state,t.id);
      site.contexts[state.context]={openAttempted:site.openAttempted,navigation:site.navigation,interaction:site.interaction};
      const v=site.contexts[next] || emptyObservation();
      site.openAttempted=v.openAttempted;site.navigation=v.navigation;site.interaction=v.interaction;
    }
    state.context=next;
  }
  function markOpen(state, id) { requireSite(state, id).openAttempted = true; }
  function markNavigation(state, id, result) {
    if (!NAV.includes(result)) throw new RangeError('navigation status');
    const site = requireSite(state, id);
    site.navigation = result;
    if (result !== 'REACHABLE') site.interaction = 'NOT_TESTED';
  }
  function markInteraction(state, id, result) {
    if (!INTERACTION.includes(result)) throw new RangeError('interaction status');
    const site = requireSite(state, id);
    if (site.navigation !== 'REACHABLE' && result !== 'NOT_TESTED') throw new Error('navigation not confirmed');
    site.interaction = result;
  }
  function report(state) {
    return {
      schema: SCHEMA,
      handling: 'LOCAL_ONLY_NO_AUTOMATIC_EXPORT',
      selectedContext:state.context,
      contexts:CONTEXTS.slice(),
      directProbes: {
        sameOrigin: {...state.sameOrigin, evidence: 'LOCAL_BROWSER_OBSERVATION'},
        corsGithub: {...state.corsGithub, evidence: 'CORS_OBSERVATION_NOT_SITE_INTERACTION'}
      },
      sites: TARGETS.map(t => {
        const site=state.sites[t.id];
        const contexts={...site.contexts,[state.context]:{openAttempted:site.openAttempted,navigation:site.navigation,interaction:site.interaction}};
        return {id:t.id,group:t.group,url:t.url,
          restrictionHypothesis:RESTRICTED_CANDIDATES.includes(t.id)?'OPERATOR_SUSPECTS_NIPR_OR_CONDITIONAL_ACCESS':'UNKNOWN',
          openAttempted:site.openAttempted,navigation:site.navigation,interaction:site.interaction,
          contexts,evidence:'OPERATOR_REPORTED'};
      })
    };
  }
  async function checkFetch(fetchImpl, kind, timeoutMs = 4000, Controller = global.AbortController) {
    if (typeof fetchImpl !== 'function' || typeof Controller !== 'function') return {status:'UNAVAILABLE'};
    const local = kind === 'same-origin';
    if (!local && kind !== 'github-cors') throw new RangeError('probe not allowlisted');
    const ac = new Controller();
    const timer = setTimeout(() => ac.abort(), timeoutMs);
    try {
      const response = await fetchImpl(local ? 'fixture.txt' : GITHUB_CORS_URL, {
        method:'GET', mode: local ? 'same-origin' : 'cors', credentials:'omit', cache:'no-store', redirect:'error', signal:ac.signal
      });
      if (!Number.isInteger(response.status)) return {status:'INCONCLUSIVE'};
      if (!response.ok) return {status:'HTTP_RESPONSE_NOT_OK', httpStatus:response.status};
      if (!local) return {status:'CORS_READABLE', httpStatus:response.status};
      const body = await response.text();
      return {status:body.trim() === 'census-fixture' ? 'PASS' : 'INCONCLUSIVE', httpStatus:response.status};
    } catch (_) {
      // TypeError / AbortError can mean CORS, network policy, timeout, DNS or TLS.
      // Client JavaScript cannot reliably classify the root cause.
      return {status:'INCONCLUSIVE'};
    } finally { clearTimeout(timer); }
  }

  function init(document, fetchImpl) {
    const state = makeState();
    const root = document.getElementById('sites');
    const workRoot = document.getElementById('work-sites');
    const output = document.getElementById('report-json');
    const language = document.getElementById('language');
    const contextSelect = document.getElementById('access-context');
    const localStatus = document.getElementById('same-origin-status');
    const corsStatus = document.getElementById('github-cors-status');
    const rows = [];
    const currentText = () => I18N[language.value] || I18N.en;
    const make = (tag, text, cls) => {const e=document.createElement(tag);if(text)e.textContent=text;if(cls)e.className=cls;return e;};
    const updateReport = () => {output.textContent = JSON.stringify(report(state),null,2);};
    for (const t of TARGETS) {
      const row = make('article', null, 'site');
      const title = make('h3', t.name);
      const link = make(t.url ? 'a' : 'button');
      if (t.url) {link.href=t.url;link.target='_blank';link.rel='noopener noreferrer';link.referrerPolicy='no-referrer';}
      else {link.type='button';}
      link.addEventListener('click',() => {markOpen(state,t.id);updateReport();});
      const navLabel=make('label'), nav=make('select'), interactionLabel=make('label'), interaction=make('select');
      nav.id='nav-'+t.id;interaction.id='interaction-'+t.id;
      navLabel.htmlFor=nav.id;interactionLabel.htmlFor=interaction.id;
      for(const status of NAV){const option=make('option');option.value=status;nav.append(option);}
      for(const status of INTERACTION){const option=make('option');option.value=status;interaction.append(option);}
      const attempted=make('p',null,'muted');
      const restricted=RESTRICTED_CANDIDATES.includes(t.id) ? make('small',null,'muted') : null;
      nav.addEventListener('change',()=>{markNavigation(state,t.id,nav.value);interaction.value=state.sites[t.id].interaction;interaction.disabled=nav.value!=='REACHABLE';updateReport();});
      interaction.addEventListener('change',()=>{markInteraction(state,t.id,interaction.value);updateReport();});
      row.append(title,link,attempted,navLabel,nav,interactionLabel,interaction);
      if(restricted)row.append(restricted);
      (t.group === 'work' ? workRoot : root).append(row);rows.push({t,link,navLabel,nav,interactionLabel,interaction,attempted,restricted});
    }
    function translate(){
      const dict=currentText();document.documentElement.lang=language.value;
      for(const element of document.querySelectorAll('[data-i18n]')){element.textContent=dict[element.dataset.i18n]||'';}
      for(const opt of contextSelect.options)opt.textContent=dict[opt.value]||opt.value;
      for(const r of rows){r.link.textContent=r.t.url?dict.open:dict.markBookmark;r.navLabel.textContent=dict.navigation;r.interactionLabel.textContent=dict.interaction;
        if(r.restricted)r.restricted.textContent=dict.restrictedHint;
        [...r.nav.options].forEach(o=>{o.textContent=dict[o.value]||o.value;});
        [...r.interaction.options].forEach(o=>{o.textContent=dict[o.value]||o.value;});
        r.attempted.textContent=state.sites[r.t.id].openAttempted?dict.attempted:dict.pending;}
      localStatus.textContent=dict[state.sameOrigin.status]||state.sameOrigin.status;
      corsStatus.textContent=dict[state.corsGithub.status]||state.corsGithub.status;
      updateReport();
    }
    language.addEventListener('change',translate);
    contextSelect.addEventListener('change',()=>{
      changeContext(state,contextSelect.value);
      for(const r of rows){const observation=state.sites[r.t.id];r.nav.value=observation.navigation;
        r.interaction.value=observation.interaction;r.interaction.disabled=observation.navigation!=='REACHABLE';}
      translate();
    });
    for(const r of rows){r.interaction.disabled=true;r.link.addEventListener('click',()=>{r.attempted.textContent=currentText().attempted;});}
    async function run(buttonId,kind,field,statusElement){
      const button=document.getElementById(buttonId);button.disabled=true;
      try{state[field]=await checkFetch(fetchImpl,kind);}
      finally{button.disabled=false;translate();}
    }
    document.getElementById('same-origin-button').addEventListener('click',()=>run('same-origin-button','same-origin','sameOrigin',localStatus));
    document.getElementById('github-cors-button').addEventListener('click',()=>run('github-cors-button','github-cors','corsGithub',corsStatus));
    translate();return state;
  }
  const api = {SCHEMA,PUBLIC_TARGETS,WORK_TARGETS,TARGETS,RESTRICTED_CANDIDATES,CONTEXTS,NAV,INTERACTION,I18N,makeState,changeContext,markOpen,markNavigation,markInteraction,report,checkFetch,init};
  if (typeof module !== 'undefined' && module.exports) module.exports=api;
  if (global.document && global.document.getElementById('sites')) init(global.document,global.fetch?.bind(global));
})(typeof globalThis === 'object' ? globalThis : this);
