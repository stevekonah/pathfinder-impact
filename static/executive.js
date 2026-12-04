async function loadExecutive(){
 const root=document.getElementById('execContent'), status=document.getElementById('execStatus');
 const seq=(loadExecutive.seq||0)+1;loadExecutive.seq=seq;root.textContent='';status.textContent='Loading approved results…';
 try{
 const year=val('execYear'), country=val('execCountry'), programme=val('execProgramme');
 const d=await req('/executive?'+new URLSearchParams({year,country,programme}));if(seq!==loadExecutive.seq)return;
 for(const [id,items,selected] of [['execCountry',d.options.countries,country],['execProgramme',d.options.programmes,programme]]){const el=document.getElementById(id);el.replaceChildren(new Option('All',''),...items.map(x=>new Option(x,x)));el.value=items.includes(selected)?selected:'';}
 const fmt=v=>v==null?'Unavailable':Number(v).toLocaleString(undefined,{maximumFractionDigits:1});
 const metrics=[['pregnancies_averted','Pregnancies averted'],['cyp','Couple-years of protection'],['maternal_deaths_averted','Maternal deaths averted'],['total_dalys_averted','DALYs averted'],['births_averted','Births averted'],['users','Estimated users']];
 const cards=(data,keys)=>'<div class="metrics">'+keys.map(([k,label])=>'<div class="metric"><b>'+esc(fmt(data[k]))+'</b><span>'+esc(label)+'</span></div>').join('')+'</div>';
 const max=Math.max(1,...d.method_contribution.map(x=>x[1]));
 root.innerHTML='<h3>Annual calendar-year impact</h3>'+cards(d.annual,metrics)+'<h3>Service-lifespan impact · provision year</h3>'+cards(d.lifetime,metrics.filter(x=>x[0]!=="users"))+'<p class="help">Separate horizons: never add these totals.</p><h3>Method contribution · service-lifespan pregnancies averted</h3>'+ (d.method_contribution.length?d.method_contribution.map(([name,v])=>'<div class="execMethod"><span>'+esc(name)+'</span><strong>'+esc(fmt(v))+'</strong><div class="execTrack"><div style="width:'+Math.max(0,Math.min(100,100*v/max))+'%"></div></div></div>').join(''):'<p>No complete method contributions available.</p>')+'<h3>Approved portfolio</h3><div id="execPortfolio"></div><h3>Organisation-wide quality and workflow</h3>'+cards({saved:d.quality.saved_scenarios,submitted:d.quality.reviews.submitted||0,approved:d.quality.reviews.approved||0,open:d.quality.issues.open,critical:d.quality.issues.critical},[['saved','Saved scenarios'],['submitted','Awaiting review'],['approved','Reviewed approvals'],['open','Open issues'],['critical','Critical issues']]);
 table('execPortfolio',['Country','Programme','Scenario','Annual pregnancies averted','CYP'],d.portfolio.map(r=>[r.country,r.programme,r.name,fmt(r.pregnancies_averted),fmt(r.cyp)]));status.textContent=d.selected_count?`${d.selected_count} approved reporting selections. ${d.note}`:'No approved reporting selections for these filters. Use reporting approval below. '+d.note;
 }catch(e){if(seq===loadExecutive.seq)status.textContent=e.message;}
}
