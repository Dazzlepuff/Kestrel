<?php
/* CLI helper for the verified pfSense 2.9 lab. Dry-run unless --apply is given.
 * Saves an on-firewall configuration backup, adds DNS-only forwarding, and
 * applies the resolver configuration with a brief DNS restart. DHCP and
 * routing remain running. A restart reconnects Unbound's pre-chroot log socket
 * after syslogd is restarted to enable remote forwarding.
 * Review and validate on other pfSense releases before use.
 */
if (PHP_SAPI !== 'cli' || !file_exists('/cf/conf/config.xml')) {
    fwrite(STDERR, "Run only in the pfSense console shell.\n");
    exit(1);
}
require_once('/etc/inc/config.inc');
require_once('/etc/inc/functions.inc');
require_once('/etc/inc/syslog.inc');
require_once('/etc/inc/unbound.inc');
require_once('/etc/inc/services.inc');

$destination = $argv[1] ?? '10.10.10.200';
if (!filter_var($destination, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4)) {
    throw new RuntimeException('Destination must be a verified IPv4 address');
}
if (!config_path_enabled('unbound')) {
    throw new RuntimeException('DNS Resolver is not enabled');
}
$custom = base64_decode(config_get_path('unbound/custom_options', ''), true);
if ($custom === false) {
    throw new RuntimeException('Existing custom options are not valid base64');
}
// Preserve settings; require manual review if these options are already managed.
$marker = '# Kestrel DNS query logging';
if (!str_contains($custom, $marker) && preg_match(
    '/^\s*(log-queries|log-replies|log-tag-queryreply|use-syslog)\s*:/m', $custom
)) {
    throw new RuntimeException('Logging options already exist; merge them manually');
}
$target = $destination . ':5514';
if (!str_contains($custom, $marker)) {
    $custom .= "\n$marker\nserver:\n    log-queries: yes\n    log-replies: no\n"
             . "    log-tag-queryreply: yes\n    use-syslog: yes\n";
}
$prospective = config_get_path('unbound', []);
$prospective['custom_options'] = base64_encode($custom);
$validation = [];
if (test_unbound_config($prospective, $validation) !== 0) {
    throw new RuntimeException('Resolver config validation failed: ' . implode("\n", $validation));
}
$slot = null;
foreach (['remoteserver', 'remoteserver2', 'remoteserver3'] as $candidate) {
    $existing = config_get_path('syslog/' . $candidate, '');
    if ($existing === $target) { $slot = $candidate; break; }
    if (!$existing && $slot === null) { $slot = $candidate; }
}
if ($slot === null) {
    throw new RuntimeException('No free remote syslog server slot; nothing changed');
}
echo "Plan: DNS query logging and forwarding to $target from LAN.\n";
if (!in_array('--apply', $argv, true)) {
    echo "Dry run; no changes. Add --apply after reviewing this script.\n";
    exit(0);
}
$backup = '/cf/conf/kestrel-before-dns-' . gmdate('Ymd\THis') . '.xml';
if (!copy('/cf/conf/config.xml', $backup) || !chmod($backup, 0600)) {
    throw new RuntimeException('Could not create private configuration backup');
}
config_set_path('unbound/custom_options', base64_encode($custom));
config_set_path('syslog/' . $slot, $target);
config_set_path('syslog/enable', true);
config_set_path('syslog/resolver', true);
config_set_path('syslog/sourceip', 'lan');
config_set_path('syslog/ipproto', 'ipv4');
write_config('Kestrel: enable DNS query telemetry and remote DNS logging');
system_syslogd_start();
// pfSense releases differ in this function's return type; check the daemon.
usleep(300000);
if (!isvalidpid('/var/run/syslog.pid')) {
    throw new RuntimeException('Syslog apply failed; inspect settings and backup');
}
if (services_unbound_configure(false) !== 0) {
    throw new RuntimeException('Resolver apply failed; inspect settings and backup');
}
echo "Saved backup on firewall: $backup\n";
echo "Resolver options applied. DHCP and routing were not restarted. Validate actual queries.\n";
