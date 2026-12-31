import os
import logging
from chibi.atlas import Chibi_atlas
from chibi.file import Chibi_path
from chibi_command.lxc import lxc
from chibi_command.lxc import delegate as lxc_delegate
from chibi_command.rsync import Rsync
from chibi_command import Result_error
from chibi_hybrid import Class_property
from chibi_lxc.file.config import Chibi_lxc_config
from chibi_donkey.donkey import Donkey
from chibi.config import configuration
from chibi_lxc.snippets import (
    find_forward_port_in_rules,
    get_iptables_nat_list,
    rule_is_for_host,
    build_iptables_port_forward,
)


donkey = Donkey( '.' )


logger = logging.getLogger( 'chibi_lxc.container' )


class Not_exists_error( Exception ):
    pass


class Creation_error( Exception ):
    pass


class Destruction_error( Exception ):
    pass


class Container_meta( type ):
    def __new__( cls, clsname, bases, clsdict ):
        clsobj = super().__new__( cls, clsname, bases, clsdict )

        if isinstance( clsobj.provision_folders, dict ):
            for k, v in clsobj.provision_folders.items():
                clsobj.provision_folders[k] = Chibi_path( v )

        containers = list(
            filter( lambda x: issubclass( x, Container ), bases ) )
        containers_with_env_vars = list(
            filter( lambda x: x.env_vars, containers ) )
        containers_with_scripts = list(
            filter( lambda x: x.scripts, containers ) )
        containers_with_status_scripts = list(
            filter( lambda x: x.status_scripts, containers ) )

        cls.set_scripts( clsobj, containers_with_scripts )
        cls.set_status_scripts( clsobj, containers_with_status_scripts )

        cls.set_env_vars( clsobj, containers_with_env_vars )

        names = ( c.name for c in containers )
        equal_names = ( clsobj.name == name for name in names )
        if any( equal_names ):
            clsobj.name = clsobj.__name__

        if clsobj.ports_forward:
            if not isinstance( clsobj.ports_forward, list ):
                raise NotImplementedError(
                    "no esta implementado que port forward no sea una lista" )
            clsobj.ports_forward = list( map(
                Chibi_atlas, clsobj.ports_forward ) )

        return clsobj

    @staticmethod
    def set_env_vars( cls_obj, containers_with_env_vars ):
        _env_vars = list(
            e for c in containers_with_env_vars for e in c.env_vars.items() )

        # _set_env_vars = set()
        env_vars = Chibi_atlas()
        for k, v in _env_vars:
            env_vars[ k ] = v

        env_vars.update( cls_obj.env_vars )
        cls_obj.env_vars = env_vars

    @staticmethod
    def set_scripts( cls_obj, containers_with_scripts ):
        _scripts = (
            s for c in containers_with_scripts for s in c.scripts )
        _set_scripts = set()
        scripts = []
        for script in _scripts:
            if script not in _set_scripts:
                scripts.append( script )
                _set_scripts.add( script )

        if cls_obj.scripts:
            for script in cls_obj.scripts:
                if script not in _set_scripts:
                    scripts.append( script )
                    _set_scripts.add( script )
            cls_obj.scripts = tuple( scripts )
        else:
            cls_obj.scripts = scripts

    @staticmethod
    def set_status_scripts( cls_obj, containers_with_scripts ):
        _set_status_scripts = set()

        _status_scripts = (
            s for c in containers_with_scripts for s in c.status_scripts )
        status_scripts = []
        for script in _status_scripts:
            if script not in _set_status_scripts:
                status_scripts.append( script )
                _set_status_scripts.add( script )

        if cls_obj.status_scripts:
            for script in cls_obj.status_scripts:
                if script not in _set_status_scripts:
                    status_scripts.append( script )
                    _set_status_scripts.add( script )
            cls_obj.status_scripts = tuple( status_scripts )
        else:
            cls_obj.status_scripts = status_scripts


class Container( metaclass=Container_meta ):
    name = "unset"
    distribution = 'rockylinux'
    arch = 'amd64'
    version = '8'

    provision_root = Chibi_path( 'home/chibi/provision/' )
    provision_folders = Chibi_atlas()
    mounts = Chibi_atlas()
    id_map = None
    lxc_include = None
    lxc_apparmor_profile = None
    scripts = None
    status_scripts = None
    extra_hosts = None
    ports_forward = None

    delegate = True

    env_vars = Chibi_atlas( {
        'PROVISION_PATH': '/' + str( provision_root ) + 'scripts'
    } )

    @Class_property
    def lxc( cls ):
        if cls.delegate:
            return lxc_delegate
        else:
            return lxc

    @Class_property
    def force_user( cls ):
        try:
            return cls._force_user
        except AttributeError:
            return None

    @force_user.setter
    def force_user( cls, value ):
        cls._force_user = value

    @Class_property
    def info( cls ):
        try:
            if cls.force_user:
                info = cls.lxc.Info.name( cls.name )
                info.add_args(
                    f"--lxcpath=/home/{cls.force_user}/.local/share/lxc" )
                result = info.run()
            else:
                result = cls.lxc.Info.name( cls.name ).run()
        except Result_error as e:
            raise Not_exists_error( e.result.error ) from e
        if not result:
            raise Not_exists_error( result.error )
        return result.result

    @Class_property
    def config( cls ):
        if os.getuid() != 0:
            return Chibi_path(
                f'~/.local/share/lxc/{cls.name}/config',
                chibi_file_class=Chibi_lxc_config )
        if cls.force_user:
            return Chibi_path(
                f'/home/{cls.force_user}/.local/share/lxc/{cls.name}/config',
                chibi_file_class=Chibi_lxc_config )
        return Chibi_path(
            f'/var/lib/lxc/{cls.name}/config',
            chibi_file_class=Chibi_lxc_config )

    @Class_property
    def exists( cls ):
        try:
            result = cls.lxc.Info.name( cls.name ).run()
        except Result_error:
            return False
        return bool( result )

    @Class_property
    def root( cls ):
        if os.getuid() != 0:
            return Chibi_path( f'~/.local/share/lxc/{cls.name}/rootfs' )
        return Chibi_path( f'/var/lib/lxc/{cls.name}/rootfs' )

    @Class_property
    def provision_folder( cls ):
        return Chibi_atlas( {
            k: cls.root + '..' + k
            for k, v in cls.provision_folders.items() } )

    @Class_property
    def mount( cls ):
        config = cls.config.open().read()
        return config.lxc.mount

    @Class_property
    def script_folder( cls ):
        return '/' + cls.provision_root + 'scripts/'

    @Class_property
    def is_running( cls ):
        return cls.info.state == 'running'

    @classmethod
    def create( cls ):
        template = cls.lxc.Create.name( cls.name ).template( 'download' )
        template = template.parameters(
            '-d', cls.distribution, '-r', cls.version,
            '--arch', cls.arch )
        print( template.preview() )
        result = template.run()
        if not result:
            raise Creation_error(
                "un error en la creacion del contenedor"
                f" '{result.return_code}' revise los output" )
        return result

    @classmethod
    def start( cls, daemon=True ):
        command = cls.lxc.Start.name( cls.name )
        if daemon:
            command.daemon()
        result = command.run()
        return result

    @classmethod
    def stop( cls ):
        command = cls.lxc.Stop.name( cls.name )
        result = command.run()
        return result

    @classmethod
    def destroy( cls, stop=False ):
        if cls.is_running and stop:
            cls.stop()
        template = cls.lxc.Destroy.name( cls.name )
        result = template.run()
        if not result:
            raise Destruction_error(
                "un error en la destruscion del contenedor"
                f" '{result.return_code}' revise los output" )
        return result

    @classmethod
    def proccess_config( cls ):
        if cls.id_map:
            config = cls.config.open().read()
            config.lxc.idmap = cls.id_map
            cls.config.open().write( config )

        if cls.lxc_include:
            if not isinstance( cls.lxc_include, list ):
                raise NotImplementedError(
                    "no esta implementado si include no es una lista" )
            config = cls.config.open().read()
            includes = config.lxc.include
            includes = list( set( includes + cls.lxc_include ) )
            config.lxc.include = includes
            cls.config.open().write( config )

        if cls.lxc_apparmor_profile:
            config = cls.config.open().read()
            if 'apparmor' not in config.lxc:
                config.lxc.apparmor = Chibi_atlas()
            config.lxc.apparmor.profile = cls.lxc_apparmor_profile
            cls.config.open().write( config )

    @classmethod
    def provision( cls ):
        hosts = configuration.chibi_lxc.hosts

        cls.proccess_config()

        for mount_entry in cls.mounts:
            cls.add_mount_entry( mount_entry )

        for k, v in cls.provision_folders.items():
            real_folder = cls.provision_folder[k]
            mount = (
                f"{real_folder}  {cls.provision_root}/{k} "
                "none bind,create=dir 0 0" )

            cls.add_mount_entry( mount )

            if v.is_a_folder and not v.endswith( '/' ):
                v = str( v ) + '/'
            Rsync.clone_dir().human().verbose().run(
                v, real_folder )
            if hosts and hosts.exists:
                hosts.copy( real_folder + 'hosts' )

    @classmethod
    def add_mount_entry( cls, mount_entry ):
        if not isinstance( mount_entry, str ):
            raise NotImplementedError(
                "no esta implementado mandar un mount.entry "
                "que no es un string" )

        config = cls.config.open().read()
        if "mount" not in config.lxc:
            config.lxc.mount = Chibi_atlas( entry=[] )
        entries = config.lxc.mount.entry
        if not isinstance( entries, list ):
            config.lxc.mount.entry = [ config.lxc.mount.entry ]
            entries = config.lxc.mount.entry

        if os.getuid() != 0:
            mount_entry = mount_entry.replace( '$USER', os.environ[ 'USER' ] )
        else:
            mount_entry = mount_entry.replace( '$USER', 'root' )
        if mount_entry not in entries:
            entries.append( mount_entry )
            cls.config.open().write( config )
        else:
            logger.warning(
                f'el mount.entry "{mount_entry}" ya se '
                'encontraba en el config' )

        real_folder = Chibi_path( mount_entry.split( ' ', 1 )[0] )
        if not real_folder.exists:
            real_folder.mkdir()

    @Class_property
    def hosts( cls ):
        if cls.extra_hosts:
            return [ cls.name, *cls.extra_hosts ]
        return [ cls.name ]

    @classmethod
    def attach( cls ):
        attach = cls.lxc.Attach.name( cls.name )
        for k, v in cls.env_vars.items():
            attach.set_var( k, v )
        return attach

    @classmethod
    def attach_script( cls, script, *args ):
        attach = cls.attach()
        for k, v in cls.env_vars.items():
            attach.set_var( k, v )
        command, script = cls._prepare_script( script )
        return attach.run( command, cls.script_folder + script, *args )

    @classmethod
    def run_scripts( cls ):
        for script in cls.scripts:
            if isinstance( script, tuple ):
                args = cls._prepare_script_arguments( *script[1:] )
                script = script[0]
                script = cls._prepare_script_name( script )
                result = cls.attach_script( script, *args )
            else:
                script = cls._prepare_script_name( script )
                result = cls.attach_script( script )
            if not result:
                logger.error(
                    f"fallo el script '{script}' se regreso el codigo "
                    f"{result.return_code}" )
                return result

    @classmethod
    def run_status_scripts( cls ):
        for script in cls.status_scripts:
            if isinstance( script, tuple ):
                args = cls._prepare_script_arguments( *script[1:] )
                script = script[0]
                script = cls._prepare_script_name( script )
                result = cls.attach_script( script, *args )
            else:
                script = cls._prepare_script_name( script )
                result = cls.attach_script( script )
            if not result:
                logger.error(
                    f"fallo el status script '{script}' se regreso el codigo "
                    f"{result.return_code}" )
                return result

    @classmethod
    def _prepare_script_arguments( cls, *args ):
        result = []
        for a in args:
            if isinstance( a, str ):
                if a.startswith( 'cls.' ):
                    a = a[4:]
                    result.append( getattr( cls, a ) )
                    continue
            result.append( a )
        return result

    @classmethod
    def _prepare_script_name( cls, script ):
        if script.startswith( 'cls.' ):
            script = script[4:]
            return getattr( cls, script )
        return script

    @staticmethod
    def _prepare_script( script ):
        if script.endswith( 'py' ):
            return 'python3', script
        return 'bash', script

    @classmethod
    def build_iptables_portforward( cls ):
        if not cls.ports_forward:
            return
        table = get_iptables_nat_list()
        for forward in cls.ports_forward:
            rule = find_forward_port_in_rules(
                forward, table.PREROUTING.rules )
            info = cls.info
            if rule:
                if not rule_is_for_host( info.ip, rule ):
                    raise NotImplementedError(
                        "no esta implementado que la regla exista "
                        f"y no sea del target, {rule}" )
            else:
                command = build_iptables_port_forward(
                    forward.protocol, forward.host, info.ip,
                    forward.guest )
                command.comment( f"chibi_lxc {cls.name}" )
                yield command
