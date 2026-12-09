/* BrowserParity SPA/PWA census: non-identifying static interface localization.
   Technical feature IDs, API labels, and machine statuses remain unchanged.
   No storage, remote translation, network traffic or user agent introspection.
*/
(function (global) {
  'use strict';
  const UI=Object.freeze({
    en:Object.freeze({
      basic:'Basic runtime test',reachability:'Website reachability census',title:'SPA / PWA runtime capability census',
      caution:'Local manual checks only. No credentials, uploads or work-data export. Use only where authorized.',
      scope:'Test scope and safety instructions',scope1:'No network scanning, account inspection, service-worker registration, permission prompts, credentials, or automatic result export. Never transfer work-environment results outside your organization without authorization.',
      scope2:'API presence is not functional verification. Public Chromium results do not qualify Menlo. Functional checks use only same-origin fixtures and small in-memory operations.',
      scope3:'Temporary storage requires separate consent. Cleanup is attempted, but remnants can survive a forced browser termination.',
      inventory:'1. Inventory APIs (read-only)',functional:'2. Run synthetic functional checks',clear:'Clear in-page results',
      featureLabel:'Find a feature',featurePlaceholder:'Filter by feature, API or category',
      storageTitle:'3. Temporary storage tests (opt-in)',storageConsent:'I explicitly permit temporary synthetic storage writes and cleanup attempts on this origin.',storageButton:'Run temporary storage tests',storageDetails:'Uses isolated, randomly named keys/databases/cache entries. Deletion is requested immediately. No existing keys or cookies are read.',
      reportTitle:'Local JSON result (never automatically transmitted)',footer:'Service-worker registration, installability, permission prompts, camera/microphone and clipboard remain untested or policy-gated. Presence does not prove persistence or permission.',
      profileTitle:'What could this runtime support?',profileHelp:'Advisory only. API presence does not establish workload readiness, PWA persistence, remote session viability or deployment authorization.',profileButton:'Assess 10 build profiles (in-page only)',
      technical:'Feature names and status codes are technical identifiers and remain in English.'
    }),
    de:Object.freeze({
      basic:'Einfacher Laufzeittest',reachability:'Website-Erreichbarkeitsprüfung',title:'SPA/PWA-Laufzeitfähigkeiten',
      caution:'Nur manuelle lokale Prüfungen. Keine Zugangsdaten, Uploads oder Weitergabe von Dienstdaten. Nur mit Genehmigung verwenden.',
      scope:'Testumfang und Sicherheitshinweise',scope1:'Keine Netzwerkscans, Kontoprüfungen, Service-Worker-Registrierung, Berechtigungsabfragen, Zugangsdaten oder automatischen Ergebnisübertragungen. Ergebnisse aus Dienstruntimes nur mit Genehmigung weitergeben.',
      scope2:'Eine vorhandene API ist kein Funktionsnachweis. Öffentliches Chromium qualifiziert Menlo nicht. Funktionsprüfungen verwenden nur synthetische Dateien derselben Herkunft und kleine Speicheroperationen.',
      scope3:'Vorübergehender Speicher benötigt gesonderte Zustimmung. Eine Bereinigung wird versucht; nach erzwungenem Browserende können Reste bleiben.',
      inventory:'1. APIs erfassen (nur lesend)',functional:'2. Synthetische Funktionen prüfen',clear:'Seitenergebnisse zurücksetzen',
      featureLabel:'Funktion suchen',featurePlaceholder:'Nach Funktion, API oder Kategorie filtern',
      storageTitle:'3. Temporären Speicher prüfen (mit Zustimmung)',storageConsent:'Ich erlaube ausdrücklich vorübergehende synthetische Speicherschreibvorgänge und Bereinigungsversuche für diese Herkunft.',storageButton:'Temporären Speicher prüfen',storageDetails:'Verwendet isolierte, zufällig benannte Schlüssel, Datenbanken und Cache-Einträge. Die Löschung wird sofort angefordert. Bestehende Schlüssel oder Cookies werden nicht gelesen.',
      reportTitle:'Lokales JSON-Ergebnis (keine automatische Übertragung)',footer:'Service-Worker-Registrierung, Installation, Berechtigungen, Kamera/Mikrofon und Zwischenablage bleiben ungetestet oder richtliniengebunden. API-Präsenz beweist keine Persistenz oder Berechtigung.',
      profileTitle:'Welche Anwendungen könnte diese Laufzeit unterstützen?',profileHelp:'Nur Orientierung. API-Präsenz beweist weder Produktreife, PWA-Persistenz, Remote-Sitzungen noch die Erlaubnis zur Bereitstellung.',profileButton:'10 Anwendungsprofile bewerten (nur lokal)',
      technical:'Technische Funktionsnamen und Statuscodes bleiben auf Englisch.'
    }),
    th:Object.freeze({
      basic:'ทดสอบรันไทม์พื้นฐาน',reachability:'ตรวจสอบการเข้าถึงเว็บไซต์',title:'สำรวจความสามารถรันไทม์ SPA / PWA',
      caution:'ตรวจสอบในหน้าเว็บด้วยตนเองเท่านั้น ห้ามใส่ข้อมูลเข้าระบบ อัปโหลด หรือส่งข้อมูลที่ทำงานออกไป ใช้เมื่อได้รับอนุญาตเท่านั้น',
      scope:'ขอบเขตการทดสอบและข้อควรระวัง',scope1:'ไม่สแกนเครือข่าย ไม่ตรวจบัญชี ไม่ลงทะเบียน Service Worker ไม่ขอสิทธิ์ ไม่ใช้รหัสผ่านหรือส่งผลลัพธ์อัตโนมัติ ห้ามส่งผลจากสภาพแวดล้อมงานโดยไม่ได้รับอนุญาต',
      scope2:'การพบ API ไม่ใช่หลักฐานว่าใช้งานได้ ผล Chromium สาธารณะไม่ยืนยัน Menlo การทดสอบใช้ข้อมูลจำลองจากต้นทางเดียวกันและหน่วยความจำขนาดเล็ก',
      scope3:'การทดสอบที่เก็บข้อมูลชั่วคราวต้องยินยอมแยกต่างหาก มีการพยายามลบข้อมูล แต่อาจมีข้อมูลตกค้างหากเบราว์เซอร์ถูกปิดกะทันหัน',
      inventory:'1. สำรวจ API (อ่านอย่างเดียว)',functional:'2. ทดสอบการทำงานแบบจำลอง',clear:'ล้างผลลัพธ์ในหน้านี้',
      featureLabel:'ค้นหาความสามารถ',featurePlaceholder:'กรองตามความสามารถ API หรือหมวดหมู่',
      storageTitle:'3. ทดสอบที่เก็บข้อมูลชั่วคราว (ต้องยินยอม)',storageConsent:'ฉันอนุญาตโดยชัดแจ้งให้เขียนข้อมูลจำลองชั่วคราวและพยายามลบข้อมูลบนต้นทางนี้',storageButton:'ทดสอบที่เก็บข้อมูลชั่วคราว',storageDetails:'ใช้คีย์ ฐานข้อมูล และแคชที่ตั้งชื่อแบบสุ่มและแยกจากข้อมูลเดิม จะพยายามลบทันที ไม่อ่านคีย์หรือคุกกี้ที่มีอยู่',
      reportTitle:'ผล JSON ภายในหน้า (ไม่ส่งอัตโนมัติ)',footer:'การลงทะเบียน Service Worker การติดตั้ง การขอสิทธิ์ กล้อง/ไมโครโฟน และคลิปบอร์ดยังไม่ผ่านการทดสอบหรืออยู่ภายใต้นโยบาย การมี API ไม่พิสูจน์ความคงอยู่หรือสิทธิ์',
      profileTitle:'รันไทม์นี้อาจรองรับแอปประเภทใด?',profileHelp:'ข้อมูลเพื่อวางแผนเท่านั้น การมี API ไม่พิสูจน์ว่าแอปพร้อมใช้งาน PWA เก็บข้อมูลถาวร เซสชันระยะไกล หรือได้รับอนุญาตให้ติดตั้ง',profileButton:'ประเมินโปรไฟล์แอป 10 แบบ (ในหน้านี้)',
      technical:'ชื่อความสามารถทางเทคนิคและรหัสสถานะยังคงเป็นภาษาอังกฤษ'
    })
  });
  const GROUPS=Object.freeze({
    en:Object.freeze({'JavaScript & execution':'JavaScript & execution','DOM, accessibility & CSS':'DOM, accessibility & CSS','Network APIs & streams':'Network APIs & streams','Workers & high-performance compute':'Workers & high-performance compute','Rendering & media':'Rendering & media','Storage & files':'Storage & files','PWA, lifecycle & policy':'PWA, lifecycle & policy','Integration & guarded surfaces':'Integration & guarded surfaces'}),
    de:Object.freeze({'JavaScript & execution':'JavaScript und Ausführung','DOM, accessibility & CSS':'DOM, Barrierefreiheit und CSS','Network APIs & streams':'Netzwerk-APIs und Datenströme','Workers & high-performance compute':'Worker und leistungsfähige Berechnung','Rendering & media':'Grafik und Medien','Storage & files':'Speicher und Dateien','PWA, lifecycle & policy':'PWA, Lebenszyklus und Richtlinien','Integration & guarded surfaces':'Integration und geschützte Schnittstellen'}),
    th:Object.freeze({'JavaScript & execution':'JavaScript และการประมวลผล','DOM, accessibility & CSS':'DOM การเข้าถึง และ CSS','Network APIs & streams':'API เครือข่ายและสตรีม','Workers & high-performance compute':'Worker และการประมวลผลประสิทธิภาพสูง','Rendering & media':'กราฟิกและสื่อ','Storage & files':'ที่เก็บข้อมูลและไฟล์','PWA, lifecycle & policy':'PWA วงจรชีวิตและนโยบาย','Integration & guarded surfaces':'การเชื่อมต่อและส่วนติดต่อที่จำกัด'}),
  });
  const LANGS=Object.freeze(['en','de','th']);
  function dictionary(lang){return UI[LANGS.includes(lang)?lang:'en'];}
  function apply(doc,lang){
    const l=LANGS.includes(lang)?lang:'en',dict=dictionary(l);
    doc.documentElement.lang=l;
    for(const element of doc.querySelectorAll('[data-i18n]')){
      const key=element.dataset.i18n;
      if(!Object.hasOwn(dict,key))continue;
      if(element.tagName==='INPUT'&&element.type==='search')element.placeholder=dict[key];
      else element.textContent=dict[key];
    }
    for(const summary of doc.querySelectorAll('details.feature-group > summary')){
      const key=summary.dataset.bpGroup || summary.textContent;
      if(!summary.dataset.bpGroup)summary.dataset.bpGroup=key;
      summary.textContent=GROUPS[l][key]||key;
    }
    return l;
  }
  function init(doc){
    const select=doc.getElementById('capability-language');if(!select)return false;
    const refresh=()=>apply(doc,select.value);
    select.addEventListener('change',refresh);refresh();return true;
  }
  const api=Object.freeze({LANGS,UI,GROUPS,dictionary,apply,init});
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else global.BPCapabilityI18n=api;
  if(global.document)init(global.document);
})(typeof globalThis==='object'?globalThis:this);
