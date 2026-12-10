const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const conf = fs.readFileSync(path.join(__dirname, '../Shadowrocket.conf'), 'utf8');
const adblockModule = fs.readFileSync(path.join(__dirname, '../modules/adblock.sgmodule'), 'utf8');

function getSection(text, name) {
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = text.match(new RegExp(`^\\[${escaped}\\]\\n([\\s\\S]*?)(?=^\\[)`, 'm'));
  if (match) return match[1];
  const fallback = text.match(new RegExp(`^\\[${escaped}\\]\\n([\\s\\S]*)$`, 'm'));
  return fallback ? fallback[1] : null;
}

function getActiveLines(section) {
  return section
    .split('\n')
    .map(line => line.trim())
    .filter(line => line && !line.startsWith('#'));
}

test('Shadowrocket.conf uses minimal whitelist routing with Apple direct and no proxy groups', () => {
  assert.equal(conf.includes('[Proxy Group]'), false, 'should not define redundant [Proxy Group] sections');

  const general = getSection(conf, 'General');
  assert(general, 'should define [General]');
  assert(general.includes('bypass-system = true'));
  assert(general.includes('doh-server = https://dns.alidns.com/dns-query,https://doh.pub/dns-query'));
  assert(general.includes('ipv6 = false'));

  const ruleLines = getActiveLines(getSection(conf, 'Rule'));
  const adblockRuleLines = getActiveLines(getSection(adblockModule, 'Rule'));

  // walter去广告 rules must appear before AdRules so DIRECT overrides work
  const adRulesIdx = ruleLines.indexOf(
    'RULE-SET,https://raw.githubusercontent.com/Cats-Team/AdRules/main/adrules.list,REJECT'
  );
  assert(adRulesIdx > 0, 'AdRules should be present after walter去广告 rules');
  assert.deepEqual(ruleLines.slice(0, adRulesIdx), adblockRuleLines);

  // Remaining routing rules after AdRules
  assert.deepEqual(ruleLines.slice(adRulesIdx), [
    'RULE-SET,https://raw.githubusercontent.com/Cats-Team/AdRules/main/adrules.list,REJECT',
    'DOMAIN-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/Apple/Apple_Domain.list,DIRECT',
    'RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/Apple/Apple.list,DIRECT',
    'DOMAIN-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/China/China_Domain.list,DIRECT',
    'RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/China/China.list,DIRECT',
    'IP-CIDR,127.0.0.0/8,DIRECT,no-resolve',
    'IP-CIDR,10.0.0.0/8,DIRECT,no-resolve',
    'IP-CIDR,172.16.0.0/12,DIRECT,no-resolve',
    'IP-CIDR,192.168.0.0/16,DIRECT,no-resolve',
    'GEOIP,CN,DIRECT',
    'FINAL,PROXY'
  ]);
});

test('Shadowrocket.conf configures TestFlight DNS in [Host]', () => {
  const hostLines = getActiveLines(getSection(conf, 'Host'));
  assert.deepEqual(hostLines, ['*testflight.apple.com = server:8.8.4.4']);
});

test('Shadowrocket.conf merges walter去广告 Map Local, Script, and MITM hostnames cleanly', () => {
  assert.deepEqual(
    getActiveLines(getSection(conf, 'Map Local')),
    getActiveLines(getSection(adblockModule, 'Map Local'))
  );

  assert.deepEqual(
    getActiveLines(getSection(conf, 'Script')),
    getActiveLines(getSection(adblockModule, 'Script'))
  );

  const mitm = getSection(conf, 'MITM');
  assert(mitm, 'should define [MITM]');
  assert(mitm.includes('enable = true'));
  assert.equal(mitm.includes('ca-p12'), false, 'must not store CA certificate data');
  assert.equal(mitm.includes('ca-passphrase'), false, 'must not store CA passphrase');
  assert.equal(mitm.includes('%APPEND%'), false, 'main config [MITM] should not use %APPEND%');

  const confHosts = mitm
    .match(/^hostname = (.+)$/m)[1]
    .split(',')
    .map(h => h.trim());
  const adblockHosts = adblockModule
    .match(/^hostname = %APPEND% (.+)$/m)[1]
    .split(',')
    .map(h => h.trim());

  for (const host of adblockHosts) {
    assert(confHosts.includes(host), `MITM hostname should include ${host}`);
  }
});
