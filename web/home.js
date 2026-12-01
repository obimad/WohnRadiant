(() => {
  const params=new URLSearchParams(location.search);
  // Preserve state bookmarks from before the homepage was introduced.
  if(params.get('land'))location.replace(`karte.html${location.search}${location.hash}`);
  document.querySelector('#einstieg').addEventListener('submit',event=>{
    event.preventDefault();
    const land=document.querySelector('#start-region').value;
    location.href=land?`karte.html?land=${encodeURIComponent(land)}`:'karte.html';
  });
})();
