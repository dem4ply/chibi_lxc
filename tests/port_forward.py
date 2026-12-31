#!/usr/bin/env python
# -*- coding: utf-8 -*-
import unittest
from unittest.mock import patch
from chibi_lxc.container import Container
from tests.snippets import (
    iptables_forwarding_fixture,
    iptables_forwarding_fixture_no_rule,
)


class Centos_test_ports( Container ):
    name = 'rocky_test'
    ports_forward = [
        {
            'protocol': 'tcp',
            'guest': 8080,
            'host': 81
        }
    ]


class Test_container_build_iptables( unittest.TestCase ):
    """
    @classmethod
    def setUpClass( cls ):
        if Centos_test.exists:
            Centos_test.destroy( stop=True )
        Centos_test.create()

    @classmethod
    def tearDownClass( cls ):
        Centos_test.destroy( stop=True )
    """

    def test_get_iptables_should_work( self ):
        try:
            iptables = Centos_test_ports._get_iptables_current_list()
            self.assertTrue( iptables )
        except Exception:
            self.skipTest( "tiene que ser root para ejecutar iptables" )

    @patch( "chibi_lxc.container.get_iptables_nat_list" )
    @patch( "chibi_lxc.container.Container.info" )
    def test_build_iptables_should_be_empty_becuase_rule_exists(
            self, info, nat_list ):
        nat_list.return_value = iptables_forwarding_fixture
        info.ip = '192.168.1.10'
        iptables = list( Centos_test_ports.build_iptables_portforward() )
        self.assertFalse( iptables )

    @patch( "chibi_lxc.container.get_iptables_nat_list" )
    @patch( "chibi_lxc.container.Container.info" )
    def test_build_iptables_without_rule_should_return_command_with_rule(
            self, info, nat_list ):
        nat_list.return_value = iptables_forwarding_fixture_no_rule
        info.ip = '192.168.1.10'
        iptables = list( Centos_test_ports.build_iptables_portforward() )
        rule = iptables[0]
        preview = rule.preview()
        expected = (
            "iptables --table nat --append PREROUTING --protocol "
            "tcp --destination-port 81 --jump DNAT "
            "--to-destination 192.168.1.10:8080 "
            "--match comment --comment chibi_lxc rocky_test"
        )
        self.assertEqual( preview, expected )
