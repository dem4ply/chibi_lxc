#!/usr/bin/env python
# -*- coding: utf-8 -*-
import unittest
from unittest.mock import patch
from chibi_atlas import Chibi_atlas
from chibi_lxc.snippets import (
    find_forward_port_in_rules,
    rule_is_for_host,
    build_iptables_port_forward,
)


iptables_fixture = Chibi_atlas( {
    'FORWARD': {
        'ACCEPT': {
            'bytes': 0, 'packets': 0 }, 'rules': []
    },
    'INPUT': {
        'ACCEPT': { 'bytes': 0, 'packets': 0 },
        'rules': [
            {
                'bytes': 600, 'destination': '0.0.0.0/0',
                'extra': {
                    'raw': 'tcp dpt:22',
                    'protocol': 'tcp',
                    'dport': '22' },
                'in': 'eth0',
                'num': 1, 'opt': '--', 'out': '*', 'pkts': 10,
                'protocol': 'tcp', 'source': '0.0.0.0/0', 'target': 'ACCEPT'},
            {
                'bytes': 0, 'destination': '0.0.0.0/0', 'extra': { 'raw': '' },
                'in': '*', 'num': 2, 'opt': '--', 'out': '*',
                'pkts': 0, 'protocol': 'all', 'source': '10.0.0.0/8',
                'target': None } ]
    },
    'OUTPUT': {
        'ACCEPT': { 'bytes': 0, 'packets': 0 }, 'rules': []
    }
} )


iptables_forwarding_fixture = Chibi_atlas( {
    'POSTROUTING': {
        'ACCEPT': { 'bytes': 0, 'packets': 0 },
        'rules': [
            {
                'bytes': 240, 'destination': '0.0.0.0/0',
                'extra': { 'raw': '' },
                'in': '*', 'num': 1, 'opt': '--', 'out': 'eth1', 'pkts': 4,
                'protocol': 'all', 'source': '192.168.1.0/24',
                'target': 'MASQUERADE'
            }
        ]
    },
    'PREROUTING': {
        'ACCEPT': { 'bytes': 600, 'packets': 10 },
        'rules': [
            {
                'bytes': 240, 'destination': '0.0.0.0/0',
                'extra': {
                    'raw': '', 'protocol': 'tcp', 'dport': '8080',
                    'to': { 'host': '192.168.1.10', 'port': '80' }
                },
                'in': 'eth0', 'num': 1, 'opt': '--', 'out': '*', 'pkts': 4,
                'protocol': 'tcp', 'source': '0.0.0.0/0', 'target': 'DNAT'
            },
            {
                'bytes': 0, 'destination': '0.0.0.0/0',
                'extra': {
                    'raw': 'tcp dpt:80 redir ports 3128',
                    'protocol': 'tcp', 'dport': '80',
                    'ports': '3128'
                },
                'in': 'eth0',
                'num': 2, 'opt': '--', 'out': '*', 'pkts': 0,
                'protocol': 'tcp', 'source': '0.0.0.0/0', 'target': 'REDIRECT'
            }
        ]
    }
} )


iptables_forwarding_fixture_no_rule = Chibi_atlas( {
    'POSTROUTING': {
        'ACCEPT': { 'bytes': 0, 'packets': 0 },
        'rules': [
            {
                'bytes': 240, 'destination': '0.0.0.0/0',
                'extra': { 'raw': '' },
                'in': '*', 'num': 1, 'opt': '--', 'out': 'eth1', 'pkts': 4,
                'protocol': 'all', 'source': '192.168.1.0/24',
                'target': 'MASQUERADE'
            }
        ]
    },
    'PREROUTING': {
        'ACCEPT': { 'bytes': 600, 'packets': 10 },
        'rules': [
            {
                'bytes': 0, 'destination': '0.0.0.0/0',
                'extra': {
                    'raw': 'tcp dpt:80 redir ports 3128',
                    'protocol': 'tcp', 'dport': '80',
                    'ports': '3128'
                },
                'in': 'eth0',
                'num': 1, 'opt': '--', 'out': '*', 'pkts': 0,
                'protocol': 'tcp', 'source': '0.0.0.0/0', 'target': 'REDIRECT'
            }
        ]
    }
} )


class Test_port_forward( unittest.TestCase ):
    @patch( "chibi_lxc.snippets.get_iptables_nat_list" )
    def test_find_forward_port_in_rules( self, nat_list ):
        nat_list.return_value = iptables_forwarding_fixture
        table = iptables_forwarding_fixture
        forward = Chibi_atlas(
            { 'guest': 8080, 'host': 81, 'protocol': 'tcp' } )
        rule = find_forward_port_in_rules( forward, table.PREROUTING.rules )
        self.assertEqual( rule.extra.dport, 81 )

    @patch( "chibi_lxc.snippets.get_iptables_nat_list" )
    def test_rule_is_for_host( self, nat_list ):
        nat_list.return_value = iptables_forwarding_fixture
        table = iptables_forwarding_fixture
        forward = Chibi_atlas(
            { 'guest': 8080, 'host': 81, 'protocol': 'tcp' } )
        rule = find_forward_port_in_rules( forward, table.PREROUTING.rules )
        self.assertTrue( rule_is_for_host( "192.168.1.10", rule ) )
        self.assertFalse( rule_is_for_host( "192.168.1.20", rule ) )

    def test_build_port_forward_should_be_expected( self ):
        command = build_iptables_port_forward(
            'tcp', '192.168.1.100', '10.0.4.1', '80' )
        expected = (
            "iptables --table nat --append PREROUTING --protocol tcp "
            "--destination-port 192.168.1.100 --jump DNAT "
            "--to-destination 10.0.4.1:80"
        )
        self.assertEqual( command.preview(), expected )
