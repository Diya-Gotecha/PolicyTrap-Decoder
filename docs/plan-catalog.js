"use strict";
window.PolicyTrapCatalog = (() => {
  const hdfc="https://customer-portal-assets.hdfcergo.com/documents/Prospectus_myOptimaSecure-81493430264.pdf";
  const niva="https://transaction.nivabupa.com/pages/doc/prospectus/Senior-First-Prospectus.pdf?v=1.2";
  const benefits="https://transactions.nivabupa.com/pages/doc/brochure/SENIOR_FIRST_0_Co_Payment_Br.pdf?v=1.1";
  const senior={ped:{months:24,url:niva+"#page=5",page:5},min:61,max:75,ageText:"61–75",source:niva,benefits,uin:"NBHHLIP27053V022627",note:"Ask for the quoted co-pay. The brochure lists a 50% standard co-pay with modification options."};
  const plans=[
   {name:"HDFC ERGO Optima Select",ped:{months:36,url:hdfc+"#page=31",page:31,scheduleMayDiffer:true},min:18,max:Infinity,ageText:"18 and above",room:"private",amounts:[5,7.5,10,15,20,25],source:hdfc,benefits:hdfc+"#page=60",uin:"HDFHLIP26058V082526",note:"Optima Select is a variant of my:Optima Secure. Check the room category on your quote because optional changes are available."},
   {...senior,name:"Niva Bupa Senior First Gold",room:"shared",amounts:[5,10]},
   {...senior,name:"Niva Bupa Senior First Platinum",room:"private",amounts:[5,10,15,20,25]}
  ];
  function assess(plan,age,cover,room){
   const ageOK=age>=plan.min && age<=plan.max;
   const coverOK=plan.amounts.includes(cover);
   const roomOK=room==="any" || plan.room===room;
   return {plan,ageOK,coverOK,roomOK,match:ageOK && coverOK && roomOK};
  }
  return { plans, assess };
})();
