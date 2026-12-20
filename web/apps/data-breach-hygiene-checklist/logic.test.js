const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const run = over => app.spec.compute(Object.assign(defaults(), over));
const none = { password: false, reused: false, twofa: false, misuse: false, email: false, phone: false, cnic: false, card: false, address: false };

test('defaults (email account, password leaked and reused, no 2FA): 8 steps, 3 of them now, in urgency order', () => {
  const r = run({});
  assert.deepEqual(r.table.rows.map(x => [x[0], x[1], x[2]]), [
    [1, 'Now', 'Change this account\u2019s password'],
    [2, 'Now', 'Sign out of every other device and session'],
    [3, 'Now', 'Change the password on every other account that used the same or a similar one'],
    [4, 'Today', 'Check the recovery phone number and recovery email'],
    [5, 'Today', 'Check mail forwarding rules and filters'],
    [6, 'Today', 'Remove apps and websites you do not use from the account'],
    [7, 'Today', 'Turn on 2-step verification'],
    [8, 'This week', 'Start using a password manager']]);
  assert.equal(r.items[0].value, '1. Change this account\u2019s password');
  assert.equal(r.items[1].value, '0 of 8 steps done');
  assert.equal(r.items[2].value, '3 urgent steps');
});

test('ticking 1-3 and 5 moves the next step to 4 and leaves no urgent step', () => {
  const r = run({ done: '1-3, 5' });
  assert.equal(r.items[0].value, '4. Check the recovery phone number and recovery email');
  assert.equal(r.items[1].value, '4 of 8 steps done');
  assert.equal(r.items[2].value, 'None');
  assert.deepEqual(r.table.rows.map(x => x[4]), ['Yes', 'Yes', 'Yes', '', 'Yes', '', '', '']);
  assert.equal(run({ done: '1-8' }).items[0].value, 'All steps done. Keep watching your accounts for a few weeks.');
});

test('CNIC and card leak from a wallet with misuse: bank block comes first and the 668 SIM check is included', () => {
  const r = run(Object.assign({}, none, { account: 'money', misuse: true, cnic: true, card: true }));
  const steps = r.table.rows.map(x => x[2]);
  assert.equal(steps[0], 'Call your bank or wallet helpline and block the account or card');
  assert.equal(steps[1], 'Block the card and ask for a new card number');
  assert.ok(steps.includes('Check which SIMs are registered on your CNIC'));
  assert.match(r.table.rows.find(x => x[2] === 'Check which SIMs are registered on your CNIC')[3], /to 668 \(PTA\)/);
  assert.ok(steps.includes('Report the fraud or hacking'));
  assert.ok(!steps.includes('Change this account\u2019s password'), 'password step only when the password leaked');
  // With 2FA already on, the plan checks it instead of asking to turn it on.
  const t = run(Object.assign({}, none, { account: 'whatsapp', phone: true, twofa: true })).table.rows.map(x => x[2]);
  assert.ok(t.includes('Check the 2-step verification phone or app is still yours') && !t.includes('Turn on 2-step verification'));
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run(none), /Tick at least one thing/);
  assert.throws(() => run({ done: '1, two' }), /"two" is not a step number/);
  assert.throws(() => run({ done: '9' }), /only 8 steps/);
  assert.throws(() => run({ done: '5-3' }), /smaller number first/);
  assert.throws(() => run({ account: 'constructor' }), /Choose a valid account type/);
});
