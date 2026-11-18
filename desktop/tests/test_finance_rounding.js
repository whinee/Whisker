const test = require('node:test');
const assert = require('node:assert/strict');

const { roundRemainingCooldownMs, formatCooldownMs } = require('../src/renderer/scripts/work-view');

const HOUR = 3600000;
const DAY = 24 * HOUR;

test('cooldown at or above 12 hours rounds up to whole days', () => {
  assert.equal(roundRemainingCooldownMs(12 * HOUR), DAY);
  assert.equal(roundRemainingCooldownMs(12 * HOUR + 1000), DAY);
  assert.equal(roundRemainingCooldownMs(DAY), DAY);
  assert.equal(roundRemainingCooldownMs(DAY + 1000), 2 * DAY);
  assert.equal(roundRemainingCooldownMs(5 * DAY + 13 * HOUR), 6 * DAY);
});

test('cooldown below 12 hours rounds up to whole hours', () => {
  assert.equal(roundRemainingCooldownMs(11 * HOUR + 59 * 60000 + 59000), 12 * HOUR);
  assert.equal(roundRemainingCooldownMs(11 * HOUR), 11 * HOUR);
  assert.equal(roundRemainingCooldownMs(7 * HOUR + 1000), 8 * HOUR);
  assert.equal(roundRemainingCooldownMs(45000), HOUR);
});

test('non-positive cooldown rounds to zero', () => {
  assert.equal(roundRemainingCooldownMs(0), 0);
  assert.equal(roundRemainingCooldownMs(-1000), 0);
  assert.equal(roundRemainingCooldownMs(-5 * HOUR), 0);
});

test('countdown label formats days and hours', () => {
  assert.equal(formatCooldownMs(DAY + 2 * HOUR), '1d 2h');
  assert.equal(formatCooldownMs(7 * HOUR), '7h');
});
