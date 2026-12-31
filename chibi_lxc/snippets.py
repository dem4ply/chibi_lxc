from chibi_atlas import Chibi_atlas
from chibi_command.network import Iptables


def get_iptables_current_list():
    return Iptables.list().run().result


def get_iptables_nat_list():
    return Iptables.list().table( 'nat' ).run().result


def find_forward_port_in_rules( forward, rules ):
    for rule in rules:
        same_protocol = forward.protocol == rule.protocol
        same_port = rule.extra.dport = forward.host
        is_target = rule.target == 'DNAT'
        if same_port and same_protocol and is_target:
            return rule


def rule_is_for_host( host, rule ):
    return rule.extra.to.host == host


def validated_forward_ports( host, port_forward ):
    table = get_iptables_nat_list()
    rules = table.PREROUTING.rules
    result = []
    for i, forward in enumerate( port_forward ):
        forward = Chibi_atlas( forward )
        rule = find_forward_port_in_rules( forward, rules )
        if rule:
            same_host = rule.extra.to.host == host
            same_port = rule.extra.to.port == port_forward.guess
            result[ i ] = same_host and same_port
        else:
            result[ i ] = False
    return result


def build_iptables_port_forward(
        protocol, host_port, dest_ip, dest_port, interface=None ):
    command = Iptables.table( 'nat' ).append( 'PREROUTING' )
    if interface:
        command.in_interface( interface )
    command.protocol( protocol ).destination_port( host_port )
    command.jump( 'DNAT' ).to_destination( dest_ip, dest_port )
    return command
