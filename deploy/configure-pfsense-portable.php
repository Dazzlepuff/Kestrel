<?php
/* Verified Kestrel lab only. Dry-run by default; private backup before apply. */
require_once('/etc/inc/config.inc');
require_once('/etc/inc/functions.inc');
require_once('/etc/inc/filter.inc');
$report = [];
ob_start();
try {
    if (PHP_SAPI !== 'cli' || get_interface_ip('lan') !== '10.10.10.1') {
        throw new RuntimeException('Run in the verified pfSense LAN console');
    }
    if (config_get_path('interfaces/wan/ipaddr') !== 'dhcp') {
        throw new RuntimeException('WAN must already use DHCP; refusing an unreviewed interface change');
    }
    $nat = config_get_path('nat/outbound/mode', 'automatic');
    if (!in_array($nat, ['', 'automatic', 'hybrid'], true)) {
        throw new RuntimeException('Review manual/disabled outbound NAT before portability');
    }
    $report['wan_type'] = 'dhcp';
    $report['nat_mode'] = $nat;
    $report['dnsallowoverride_option_present'] = config_get_path('system/dnsallowoverride', null) !== null;
    $report['existing_boot_command_type'] = gettype(config_get_path('system/shellcmd', []));
    if (in_array('--inspect', $argv, true)) {
        $report['status'] = 'inspected';
    } else {
        $checker = file_get_contents(__DIR__ . '/pfsense_logging_check.php');
        if (!str_contains($checker, 'KESTREL_LOGGING_BOOT_CHECK_V1')) {
            throw new RuntimeException('Logging helper missing');
        }
        $install = '/* KESTREL_LOGGING_BOOT_CHECK_V1 */ umask(0077); file_put_contents("/conf/kestrel-logging-check.php", base64_decode("'
                 . base64_encode($checker) . '"));';
        $boot = '/usr/local/bin/php -r ' . escapeshellarg($install)
              . ' && /usr/sbin/daemon -f -o /var/log/kestrel-logging-check.log'
              . ' -p /var/run/kestrel-logging-check.pid /bin/sh -c '
              . escapeshellarg('sleep 30; exec /usr/local/bin/php /conf/kestrel-logging-check.php');
        $commands = config_get_path('system/shellcmd', []);
        if (!is_array($commands)) { $commands = $commands ? [$commands] : []; }
        $commands = array_values(array_filter($commands, fn($command) => !str_contains($command, 'KESTREL_LOGGING_BOOT_CHECK_V1')));
        $commands[] = $boot;
        $aliasName = 'KestrelPrivateUpstream';
        $addresses = '10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 100.64.0.0/10 169.254.0.0/16';
        $aliases = config_get_path('aliases/alias', []);
        foreach ($aliases as $alias) {
            if (($alias['name'] ?? '') === $aliasName && ($alias['address'] ?? '') !== $addresses) {
                throw new RuntimeException('Unexpected existing private-upstream alias');
            }
        }
        $aliases = array_values(array_filter($aliases, fn($alias) => ($alias['name'] ?? '') !== $aliasName));
        $aliases[] = ['name' => $aliasName, 'type' => 'network', 'address' => $addresses,
                      'descr' => 'Kestrel portable demo: private upstream destinations'];
        $remove = [
            'Kestrel: service VM SSH management tunnel only',
            'Kestrel: block guest access to home LAN',
            'Kestrel: block routed IPv6 on IPv4 demo LAN',
            'Kestrel portable: allow local DNS', 'Kestrel portable: block connected upstream',
            'Kestrel portable: block private upstream destinations', 'Kestrel portable: block routed IPv6',
        ];
        $rules = array_values(array_filter(config_get_path('filter/rule', []),
            fn($rule) => !in_array($rule['descr'] ?? '', $remove, true)));
        $policies = [
            ['type' => 'pass', 'protocol' => 'tcp/udp', 'descr' => 'Kestrel portable: allow local DNS',
             'destination' => ['address' => '10.10.10.1', 'port' => '53']],
            ['descr' => 'Kestrel portable: block connected upstream', 'destination' => ['network' => 'wan']],
            ['descr' => 'Kestrel portable: block private upstream destinations', 'destination' => ['address' => $aliasName]],
            ['ipprotocol' => 'inet6', 'descr' => 'Kestrel portable: block routed IPv6', 'destination' => ['any' => '']],
        ];
        $add = [];
        foreach ($policies as $index => $policy) {
            $add[] = array_merge(['type' => 'block', 'interface' => 'lan', 'ipprotocol' => 'inet',
                'source' => ['any' => ''], 'log' => true, 'tracker' => (string)(time() + $index),
                'created' => ['time' => time(), 'username' => 'Kestrel portability']], $policy);
        }
        $report['planned_rules'] = array_column($add, 'descr');
        $report['boot_logging_checks'] = '30 and 90 seconds after late boot commands';
        $report['status'] = 'dry-run';
        if (in_array('--apply', $argv, true)) {
            $backup = '/cf/conf/kestrel-before-portability-' . gmdate('Ymd\THis') . '.xml';
            if (!copy('/cf/conf/config.xml', $backup) || !chmod($backup, 0600)) {
                throw new RuntimeException('Could not create private configuration backup');
            }
            config_set_path('aliases/alias', $aliases);
            config_set_path('filter/rule', array_merge($add, $rules));
            config_set_path('system/shellcmd', $commands);
            config_del_path('interfaces/wan/blockpriv');
            write_config('Kestrel: portable uplink isolation and conditional boot logging recovery');
            if (filter_configure() != 0) {
                throw new RuntimeException('Filter reload failed; inspect active rules and saved backup');
            }
            foreach (explode(' ', $addresses) as $network) {
                exec('/sbin/pfctl -k 10.10.10.0/24 -k ' . escapeshellarg($network) . ' 2>&1');
            }
            $report['backup'] = $backup;
            $report['status'] = 'applied';
        }
    }
    $report['ok'] = true;
} catch (Throwable $error) {
    $report['ok'] = false;
    $report['error'] = $error->getMessage();
}
$report['messages'] = ob_get_clean();
$json = json_encode($report, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES);
file_put_contents('/tmp/kestrel-portability-result.json', $json);
echo $json . "\n";
// Only a short-lived, LAN-local receiver of this non-secret status report.
$context = stream_context_create(['http' => ['method' => 'POST', 'timeout' => 5,
    'header' => "Content-Type: application/json\r\n", 'content' => $json]]);
@file_get_contents('http://10.10.10.200:8010/result', false, $context);
exit($report['ok'] ? 0 : 1);
