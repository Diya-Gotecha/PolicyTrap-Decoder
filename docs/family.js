"use strict";
const {plans, assess} = window.PolicyTrapCatalog;
const roles = ['Mother', 'Father', 'Sister', 'Brother', 'Self', 'Partner', 'Child', 'Other'];
const el = id => document.getElementById(id);
const make = (tag, text = '') => Object.assign(document.createElement(tag), {textContent:text});
const label = (text, input) => { const item = make('label', text); item.append(input); return item; };
const option = (value, text = value) => Object.assign(make('option',text),{value});
const select = values => { const item = make('select'); item.append(...values.map(v => option(v))); return item; };
const link = (text, href) => Object.assign(make('a',text),{href,target:'_blank',rel:'noopener noreferrer'});
const button = text => Object.assign(make('button',text), {type:'button',className:'light'});
const field = (type, props) => Object.assign(make('input'),{type,...props});
function person(role = 'Mother') {
  const roleInput = select(roles); roleInput.value = role;
  const age = field('number',{min:0,max:120,step:1,required:true,inputMode:'numeric'});
  const conditionStatus = select([]);
  conditionStatus.className = 'condition-status';
  conditionStatus.append(option('skip','Prefer not to say'), option('none','No known condition'),
    option('yes','Yes'), option('unknown','Not sure'));
  const condition = field('text',{maxLength:120,autocomplete:'off',spellcheck:false,placeholder:'e.g. diabetes or asthma'});
  condition.className = 'condition-note';
  const noteLabel = label('Condition name (optional)',condition);
  noteLabel.hidden = true;
  conditionStatus.onchange = () => {
    noteLabel.hidden = conditionStatus.value !== 'yes';
    if (noteLabel.hidden) condition.value = '';
  };
  const row = make('div');
  row.className = 'row';
  const remove = button('Remove member');
  remove.onclick = () => {
    row.remove();
    el('comparison').replaceChildren();
    el('add-person').disabled = false;
  };
  row.append(label('Family member',roleInput),label('Age at last birthday',age),
    label('Pre-existing condition?',conditionStatus),noteLabel, remove);
  el('people').append(row);
  el('add-person').disabled = el('people').children.length >= 12;
}
el('add-person').onclick = () => person('Other');
for (const role of ['Mother','Father','Sister','Brother']) person(role);
el('compare-form').oninput = () => el('comparison').replaceChildren();
function clearHealthDetails() {
  for (const row of el('people').children) {
    const status = row.querySelector('.condition-status');
    status.value = 'skip'; status.onchange();
  }
  el('comparison').replaceChildren();
}
el('clear-conditions').onclick = clearHealthDetails;
window.addEventListener('pagehide', clearHealthDetails);
el('compare-form').onsubmit = event => {
  event.preventDefault();
  const target = el('comparison'); target.replaceChildren();
  if (!el('people').children.length) {target.append(make('p','Add at least one family member.')); return;}
  target.append(make('h2', 'Results for each person separately'));
  const cover = Number(el('cover').value);
  const room = el('room-preference').value;
  for (const row of el('people').children) {
    const member = row.querySelector('select').value, age = row.querySelector('input').valueAsNumber;

    const box = make('article'); box.append(make('h3',member + ' · age ' + age));
    const conditionStatus = row.querySelector('.condition-status').value;
    const condition = conditionStatus === 'yes' ? row.querySelector('.condition-note').value.trim() : '';
    const showPED = conditionStatus === 'yes' || conditionStatus === 'unknown';
    if (showPED) {
      box.append(make('p', condition ? 'Condition to check: '+condition+'.' : 'Pre-existing conditions: check required.'));
      box.append(make('p','A condition does not automatically decide enrolment. Disclose the requested history accurately when applying, and ask for written acceptance, any waiting period, exclusions, or rider terms. The standard waiting periods below are not a decision for this person.'));
    }
    if (age < 18) {
      box.append(make('p','Dependent-child eligibility and family-floater combinations are not verified in this catalog.'));
    } else {
      const list = make('ul');
      for (const {plan,match,ageOK,coverOK,roomOK} of plans.map(plan => assess(plan, age, cover, room))) {
        const misses = [ageOK ? '' : 'adult entry age',coverOK ? '' : 'cover amount',roomOK ? '' : 'room preference'].filter(Boolean);
        const item = make('li',plan.name + ': ' + (match ? 'matches the selected filters' : 'does not match ' + misses.join(', ')) + '. ');
        item.append(link('Prospectus',plan.source), ' · ',link('Benefits',plan.benefits),make('small','UIN '+plan.uin+' · '+plan.note));
        if (showPED) {
          const ped = plan.ped;
          const wording = ped ? 'Standard pre-existing-condition wait: '+ped.months+' months of continuous coverage. '+
            (ped.scheduleMayDiffer ? 'The issued schedule can specify different terms. ' : '') :
            'Standard pre-existing-condition waiting period not verified. ';
          const caveat = make('p',wording+'Confirm how the condition is handled, including any exception or portability credit. ');
          if (ped) caveat.append(link('Prospectus PDF page '+ped.page,ped.url));
          item.append(caveat);
        }
        list.append(item);
      }
      box.append(list);
    }
    target.append(box);
  }
  target.append(make('p','Before buying, verify a written premium quote, family composition, waiting periods, co-pay, exclusions, and your hospital network. Matching filters do not establish acceptance.'));
};
