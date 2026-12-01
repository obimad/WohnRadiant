const states={'01':'Schleswig-Holstein','02':'Hamburg','03':'Niedersachsen','04':'Bremen','05':'Nordrhein-Westfalen','06':'Hessen','07':'Rheinland-Pfalz','08':'Baden-Württemberg','09':'Bayern','10':'Saarland','11':'Berlin','12':'Brandenburg','13':'Mecklenburg-Vorpommern','14':'Sachsen','15':'Sachsen-Anhalt','16':'Thüringen'};
const $=id=>document.getElementById(id);
async function start(){
 const response=await fetch('data/hospital-register-audit.json');if(!response.ok)throw new Error('Datenbericht nicht verfügbar.');const report=await response.json();
 $('audit-status').textContent=`${report.official_sites.toLocaleString('de-DE')} amtliche Datenzeilen geprüft. ${report.name_address_matches.toLocaleString('de-DE')} deutliche Namens-/Adresszuordnungen, ${report.review_needed.toLocaleString('de-DE')} offene Zuordnungen. Kein Vollständigkeitsnachweis.`;
 $('audit-method').textContent=report.method;
 const available=new Set(report.rows.map(row=>row.state_code));
 for(const [code,name]of Object.entries(states).filter(([code])=>available.has(code)).sort((a,b)=>a[1].localeCompare(b[1],'de'))){const option=document.createElement('option');option.value=code;option.textContent=name;$('audit-state').append(option);}
 function render(){
  const search=$('audit-search').value.toLocaleLowerCase('de-DE');const code=$('audit-state').value;
  const rows=report.rows.filter(row=>(!code||row.state_code===code)&&(!$('audit-review').checked||row.status==='review_needed')&&`${row.name} ${row.site_name} ${row.city} ${row.postcode}`.toLocaleLowerCase('de-DE').includes(search));
  $('audit-count').textContent=`${rows.length.toLocaleString('de-DE')} Treffer${rows.length>100?' · die ersten 100 werden angezeigt, bitte die Suche eingrenzen':''}.`;$('audit-rows').replaceChildren();
  for(const row of rows.slice(0,100)){
   const tr=document.createElement('tr');for(const text of [row.site_name&&row.site_name!==row.name?`${row.name} · ${row.site_name}`:row.name,`${row.street}, ${row.postcode} ${row.city}`,row.status==='name_address_match'?`Namens-/Adresszuordnung: ${row.osm_name}`:'Zuordnung offen · weiter prüfen']){const td=document.createElement('td');td.textContent=text;tr.append(td);}$('audit-rows').append(tr);
  }
 }
 for(const id of ['audit-search','audit-state','audit-review'])$(id).addEventListener('input',render);render();
}
start().catch(error=>$('audit-status').textContent=error.message);
