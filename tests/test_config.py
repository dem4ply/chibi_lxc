#!/usr/bin/env python
# -*- coding: utf-8 -*-
import unittest

from chibi_lxc.config import Containers
from chibi_lxc.container import Container


class Centos_test( Container ):
    pass


class Centos_id_map( Centos_test ):
    id_map = [
        "u 0 100000 3200",
        "g 0 100000 3200"
    ]


class Centos_include( Centos_test ):
    lxc_include = [
        "/usr/share/lxc/config/nesting.conf"
    ]


class Centos_apparmor_profile( Centos_test ):
    lxc_apparmor_profile = "app_armor_profile"


class Test_config_container( unittest.TestCase ):
    def test_container( self ):
        config = Containers()
        self.assertNotIn( Centos_test.name, config )
        config.add( Centos_test )
        self.assertIn( Centos_test.name, config )
        self.assertEqual( config[ Centos_test.name ], Centos_test )


class Test_config_id_map( unittest.TestCase ):
    def test_should_be_expected( self ):
        if not Centos_id_map.exists:
            Centos_id_map.create()
        Centos_id_map.proccess_config()
        config = Centos_id_map.config.open().read()
        self.assertEqual( config.lxc.idmap, Centos_id_map.id_map )
        Centos_id_map.destroy()


class Test_config_include( unittest.TestCase ):
    def test_should_be_expected( self ):
        if not Centos_include.exists:
            Centos_include.create()
        Centos_include.proccess_config()
        config = Centos_include.config.open().read()
        self.assertIn( Centos_include.lxc_include[0], config.lxc.include )
        Centos_include.destroy()


class Test_config_app_armor_profile( unittest.TestCase ):
    def test_should_be_expected( self ):
        if not Centos_apparmor_profile.exists:
            Centos_apparmor_profile.create()
        Centos_apparmor_profile.proccess_config()
        config = Centos_apparmor_profile.config.open().read()
        self.assertEqual(
            config.lxc.apparmor.profile,
            Centos_apparmor_profile.lxc_apparmor_profile )
        Centos_apparmor_profile.destroy()
