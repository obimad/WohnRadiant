// Classic script also runs when index.html is opened directly as a local file.
(() => {
  if(location.protocol==='file:'){
    document.title='WohnRadiant starten';
    const main=document.createElement('main');main.className='start-guide';
    const heading=document.createElement('h1');heading.textContent='WohnRadiant starten';
    const note=document.createElement('p');note.textContent='Die Kartendaten und die Bundeslandauswahl benötigen den lokalen Atlas-Server.';
    const steps=document.createElement('ol');
    for(const text of ['Im Projektordner „WohnRadiant-starten.cmd“ doppelklicken.','Die Karte öffnet sich anschließend automatisch im Browser.']){const item=document.createElement('li');item.textContent=text;steps.append(item);}
    const link=document.createElement('a');link.href='http://127.0.0.1:8765/';link.textContent='Bereits gestarteten Atlas öffnen';
    main.append(heading,note,steps,link);document.body.replaceChildren(main);return;
  }
  import('./atlas.js?v=20261201-kreise').catch(error=>{
    const status=document.getElementById('map-status');status.hidden=false;status.textContent='Die Anwendung konnte nicht geladen werden. Bitte WohnRadiant-starten.cmd ausführen und die Seite neu laden.';status.classList.add('error-note');console.error(error);
  });
})();
