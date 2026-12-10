/* Task entry points use existing navigation and permission checks. */
function homeOpen(id){
 const buttons=Array.from(document.querySelectorAll('.tabs button'));
 const b=buttons.find(x=>x.getAttribute('onclick')?.includes("tab('"+id+"',"));
 if(b&&!b.classList.contains('hidden')){b.click();document.getElementById(id)?.querySelector('h2')?.scrollIntoView({block:'start'});}
}
