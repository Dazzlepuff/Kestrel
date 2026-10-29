"""Guard the management cutover against unrelated bridge or hostname changes."""
import unittest

from scripts.proxmox_portable import network_config, host_config


NETWORK = '''auto lo
iface lo inet loopback

iface nic0 inet manual
iface enx00051b6736ec inet manual

auto vmbr0
iface vmbr0 inet static
\taddress 192.168.0.67/24
\tgateway 192.168.0.2
\tbridge-ports nic0
\tbridge-stp off
\tbridge-fd 0

auto vmbr1
iface vmbr1 inet manual
\tbridge-ports enx00051b6736ec
\tbridge-stp off
\tbridge-fd 0

source /etc/network/interfaces.d/*
'''


class PortableNetworkTest(unittest.TestCase):
    def test_staging_keeps_the_existing_management_path(self):
        staged = network_config(NETWORK)
        self.assertIn('address 192.168.0.67/24', staged)
        self.assertIn('gateway 192.168.0.2', staged)
        self.assertIn('address 10.10.10.2/24', staged)
        self.assertEqual(staged.count('gateway '), 1)
        self.assertTrue(staged.endswith('source /etc/network/interfaces.d/*\n'))

    def test_final_configuration_has_one_private_gateway_and_same_bridges(self):
        final = network_config(NETWORK, final=True)
        self.assertNotIn('192.168.0.', final)
        self.assertIn('iface vmbr0 inet manual', final)
        self.assertIn('address 10.10.10.2/24', final)
        self.assertIn('gateway 10.10.10.1', final)
        self.assertEqual(final.count('gateway '), 1)
        self.assertIn('net.ipv6.conf.vmbr0.disable_ipv6=1', final)
        for line in NETWORK.splitlines():
            if 'bridge-' in line or line.startswith('source ') or line.startswith('iface nic'):
                self.assertIn(line, final)

    def test_unexpected_or_duplicate_interfaces_are_rejected(self):
        for unexpected in [NETWORK.replace('bridge-ports nic0', 'bridge-ports other'),
                           NETWORK.replace('gateway 192.168.0.2', 'gateway 192.168.0.1'),
                           NETWORK + '\niface vmbr0 inet manual\n',
                           NETWORK.replace('iface vmbr1 inet manual', 'iface vmbr1 inet static')]:
            with self.subTest(config=unexpected):
                with self.assertRaises(ValueError):
                    network_config(unexpected, final=True)

    def test_hostname_migration_preserves_other_hosts(self):
        original = '127.0.0.1 localhost\n192.168.0.67 pve.home pve\n::1 localhost\n'
        self.assertEqual(host_config(original), '127.0.0.1 localhost\n10.10.10.2 pve.home pve\n::1 localhost\n')
        with self.assertRaises(ValueError):
            host_config(original.replace('192.168.0.67', '192.168.0.68'))


if __name__ == '__main__':
    unittest.main()
