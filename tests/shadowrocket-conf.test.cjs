const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const conf = fs.readFileSync(path.join(__dirname, '../Shadowrocket.conf'), 'utf8');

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
  const settings = getActiveLines(general);
  assert.deepEqual(settings.filter(line => /^(dns|doh)-server *=/.test(line)), [
    'dns-server = https://dns.alidns.com/dns-query,https://doh.pub/dns-query'
  ]);
  const routes = settings.find(line => line.startsWith('tun-excluded-routes = ')).split(' = ')[1].split(', ');
  assert(!routes.includes('127.0.0.0/8'));
  assert(!routes.includes('198.18.0.0/15'));
  assert(routes.includes('10.0.0.0/8'));
  assert(general.includes('ipv6 = false'));

  const ruleLines = getActiveLines(getSection(conf, 'Rule'));
  assert.deepEqual(ruleLines, [
    'DOMAIN-SUFFIX,czryz.ink,DIRECT',
    'DOMAIN,weatherkit.apple.com,PROXY',
    'DOMAIN,weatherkit.pages.dev,PROXY',
    'DOMAIN-SET,https://raw.githubusercontent.com/Cats-Team/AdRules/main/adrules_domainset.txt,REJECT',
    'DOMAIN-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/Apple/Apple_Domain.list,DIRECT',
    'RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/Apple/Apple.list,DIRECT',
    'DOMAIN-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/ChinaMax/ChinaMax_Domain.list,DIRECT',
    'RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Shadowrocket/China/China.list,DIRECT',
    'IP-CIDR,127.0.0.0/8,DIRECT,no-resolve',
    'IP-CIDR,10.0.0.0/8,DIRECT,no-resolve',
    'IP-CIDR,172.16.0.0/12,DIRECT,no-resolve',
    'IP-CIDR,192.168.0.0/16,DIRECT,no-resolve',
    'GEOIP,CN,DIRECT,no-resolve',
    'FINAL,PROXY'
  ]);
});

test('Shadowrocket.conf configures TestFlight DNS in [Host]', () => {
  const hostLines = getActiveLines(getSection(conf, 'Host'));
  assert.deepEqual(hostLines, ['*testflight.apple.com = server:8.8.4.4']);
});

test('Shadowrocket.conf leaves adblock scripts to modules/adblock.sgmodule and keeps MITM enabled safely', () => {
  assert.equal(conf.includes('[Map Local]'), false, 'should not duplicate Map Local from modules/adblock.sgmodule');
  assert.deepEqual(getActiveLines(getSection(conf, 'Script')), [], 'should not duplicate scripts from modules/adblock.sgmodule');

  const mitm = getSection(conf, 'MITM');
  assert(mitm, 'should define [MITM]');
  assert(mitm.includes('enable = true'));
  assert.equal(mitm.includes('ca-p12'), false, 'must not store CA certificate data');
  assert.equal(mitm.includes('ca-passphrase'), false, 'must not store CA passphrase');
  assert.equal(mitm.includes('%APPEND%'), false, 'main config [MITM] should not use %APPEND%');
  assert.equal(mitm.includes('goblin.hupu.com'), false, 'module hostnames belong in modules/adblock.sgmodule');
});
