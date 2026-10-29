<?php
/* Scoped to the verified IPv4-only Kestrel lab. Review before using elsewhere.
 * Dry-run by default. Does not change interface addresses, NAT, DHCP, or DNS.
 */
if (PHP_SAPI !== 'cli' || !file_exists('/cf/conf/config.xml')) {
    throw new RuntimeException('Run only in the pfSense console shell');
}
require_once('/etc/inc/config.inc');
require_once('/etc/inc/functions.inc');
require_once('/etc/inc/filter.inc');
if (get_interface_ip('lan') !== '10.10.10.1') {
    throw new RuntimeException('Unexpected LAN address; review this policy manually');
}
$rules = config_get_path('filter/rule', []);
$policies = [
    ['descr' => 'Kestrel: service VM SSH management tunnel only', 'ipprotocol' => 'inet',
     'type' => 'pass', 'protocol' => 'tcp', 'source' => ['address' => '10.10.10.200'],
     'destination' => ['address' => '192.168.0.67', 'port' => '22']],
    ['descr' => 'Kestrel: block guest access to home LAN', 'ipprotocol' => 'inet',
     'destination' => ['address' => '192.168.0.0/24']],
    ['descr' => 'Kestrel: block routed IPv6 on IPv4 demo LAN', 'ipprotocol' => 'inet6',
     'destination' => ['any' => '']],
];
$additions = [];
foreach ($policies as $index => $policy) {
    $matches = array_filter($rules, fn($rule) => ($rule['descr'] ?? '') === $policy['descr']);
    if ($matches) { continue; }
    $additions[] = array_merge([
        'type' => 'block', 'interface' => 'lan', 'source' => ['any' => ''],
        'log' => true, 'tracker' => (string)(time() + $index),
        'created' => ['time' => time(), 'username' => 'Kestrel deployment'],
    ], $policy);
}
echo "Plan: block LAN ingress to 192.168.0.0/24 and routed IPv6 before general allows.\n";
echo "Home-side Proxmox access and LAN-side pfSense management remain available.\n";
echo "Exception: only service VM 10.10.10.200 to Proxmox 192.168.0.67 TCP 22.\n";
if (!in_array('--apply', $argv, true)) {
    echo "Dry run; no changes.\n";
    exit(0);
}
if (!$additions) {
    echo "Named policies already exist; inspect them if their configuration was edited.\n";
    exit(0);
}
$backup = '/cf/conf/kestrel-before-isolation-' . gmdate('Ymd\THis') . '.xml';
if (!copy('/cf/conf/config.xml', $backup) || !chmod($backup, 0600)) {
    throw new RuntimeException('Could not create private configuration backup');
}
config_set_path('filter/rule', array_merge($additions, $rules));
write_config('Kestrel: isolate guest LAN from home and block routed guest IPv6');
if (filter_configure() != 0) {
    throw new RuntimeException('Firewall apply reported failure; inspect active rules and backup');
}
// Expire only old guest-to-home states so existing connections cannot bypass
// the newly applied rule. Never flush all firewall states.
passthru('/sbin/pfctl -k 10.10.10.0/24 -k 192.168.0.0/24', $status);
if ($status !== 0) {
    throw new RuntimeException('Rules applied; targeted state expiry needs manual inspection');
}
echo "Saved backup on firewall: $backup\n";
echo "Isolation policy applied; verify guest-to-home denial and DNS/Internet access.\n";
