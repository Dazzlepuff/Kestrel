<?php
/* KESTREL_LOGGING_BOOT_CHECK_V1: local probes; restart only when logging is stale. */
require_once('/etc/inc/config.inc');
require_once('/etc/inc/functions.inc');
require_once('/etc/inc/services.inc');

function kestrel_probe_logging(): bool {
    $name = 'kestrel-logcheck-' . getmypid() . '-' . bin2hex(random_bytes(3)) . '.invalid';
    $packet = pack('n6', random_int(1, 65535), 0x0100, 1, 0, 0, 0);
    foreach (explode('.', $name) as $label) { $packet .= chr(strlen($label)) . $label; }
    $packet .= "\0" . pack('n2', 1, 1);
    $socket = @stream_socket_client('udp://127.0.0.1:53', $errno, $error, 2);
    if (!$socket) { return false; }
    stream_set_timeout($socket, 2);
    fwrite($socket, $packet);
    fread($socket, 512);
    fclose($socket);
    for ($attempt = 0; $attempt < 5; $attempt++) {
        usleep(200000);
        $file = @fopen('/var/log/resolver.log', 'rb');
        if (!$file) { continue; }
        $stat = fstat($file);
        fseek($file, max(0, $stat['size'] - 65536));
        $tail = stream_get_contents($file, 65536);
        fclose($file);
        if (str_contains($tail, $name)) { return true; }
    }
    return false;
}

$lock = fopen('/var/run/kestrel-logging-check.lock', 'c');
if (!$lock || !flock($lock, LOCK_EX | LOCK_NB)) { return; }
$once = in_array('--once', $argv ?? [], true);
foreach ($once ? [0] : [0, 60] as $delay) {
    if ($delay) { sleep($delay); }
    $custom = base64_decode(config_get_path('unbound/custom_options', ''), true);
    if (!config_path_enabled('unbound') || !$custom || !str_contains($custom, '# Kestrel DNS query logging')) {
        echo "Kestrel: managed query logging is not enabled; no action.\n";
        break;
    }
    if (!isvalidpid('/var/run/syslog.pid')) {
        echo "Kestrel: syslog is not ready; no resolver restart.\n";
        continue;
    }
    if (kestrel_probe_logging()) {
        echo "Kestrel: local DNS query logging verified.\n";
        continue;
    }
    echo "Kestrel: query logging is stale; reapplying saved resolver settings once.\n";
    if (services_unbound_configure(false) !== 0 || !kestrel_probe_logging()) {
        echo "Kestrel: resolver logging recovery failed; operator attention required.\n";
        if ($once) { exit(1); }
    } else {
        echo "Kestrel: query logging recovered; DHCP and routing were not restarted.\n";
    }
}
flock($lock, LOCK_UN);
fclose($lock);
