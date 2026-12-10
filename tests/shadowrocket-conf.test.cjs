const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const confPath = path.join(__dirname, '../Shadowrocket.conf');
const conf = fs.readFileSync(confPath, 'utf8');

function getSection(text, name) {
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = text.match(new RegExp(`^\\[${escaped}\\]\\n([\\s\\S]*?)(?=^\\[|\\Z)`, 'm'));
  if (match) return match[1];
  const fallback = text.match(new RegExp(`^\\[${escaped}\\]\\n([\\s\\S]*)$`, 'm'));
  return fallback ? fallback[1] : null;
}

test('Shadowrocket.conf uses minimal whitelist routing without redundant proxy groups', () => {
  assert.equal(conf.includes('[Proxy Group]'), false, 'should not define redundant [Proxy Group] sections');

  const general = getSection(conf, 'General');
  assert(general, 'should define [General]');
  assert(general.includes('bypass-system = true'));
  assert(general.includes('doh-server = https://dns.alidns.com/dns-query,https://doh.pub/dns-query'));
  assert(general.includes('ipv6 = false'));

  const ruleSection = getSection(conf, 'Rule');
  assert(ruleSection, 'should define [Rule]');
  const activeRules = ruleSection
    .split('\n')
    .map(line => line.trim())
    .filter(line => line && !line.startsWith('#'));

  assert.deepEqual(activeRules, [
    'RULE-SET,https://raw.githubusercontent.com/Cats-Team/AdRules/main/adrules.list,REJECT',
    'RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/China/China.list,DIRECT',
    'IP-CIDR,127.0.0.0/8,DIRECT,no-resolve',
    'IP-CIDR,10.0.0.0/8,DIRECT,no-resolve',
    'IP-CIDR,172.16.0.0/12,DIRECT,no-resolve',
    'IP-CIDR,192.168.0.0/16,DIRECT,no-resolve',
    'GEOIP,CN,DIRECT',
    'FINAL,PROXY'
  ]);
});

test('Shadowrocket.conf enables MITM for installed modules without storing CA credentials', () => {
  const mitm = getSection(conf, 'MITM');
  assert(mitm, 'should define [MITM]');
  assert(mitm.includes('enable = true'));
  assert.equal(mitm.includes('ca-p12'), false, 'must not store CA certificate data');
  assert.equal(mitm.includes('ca-passphrase'), false, 'must not store CA passphrase');
});
