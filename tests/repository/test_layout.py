"""Check the two boundaries that matter when moving/sharing this repository."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / 'firmware/power_deck'
APP = ROOT / 'apps/power_deck_monitor'


class RepositoryTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'requires a C preprocessor')
    def test_clean_defaults_and_private_wifi_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            shutil.copy2(FW / 'main/Inc/deck_config.h', path / 'deck_config.h')
            def macros():
                result = subprocess.check_output(['cc', '-E', '-dM', '-x', 'c', str(path / 'deck_config.h')], text=True)
                return dict(line.removeprefix('#define ').split(' ', 1) for line in result.splitlines() if line.startswith('#define ') and ' ' in line.removeprefix('#define '))
            defaults = macros()
            self.assertEqual(defaults['POWER_WIFI_SSID'], '"YOUR_WIFI_SSID"')
            self.assertEqual(defaults['POWER_WIFI_PASSWORD'], '"YOUR_WIFI_PASSWORD"')
            (path / 'deck_config.local.h').write_text('#define POWER_WIFI_SSID "TEST_NETWORK"\n#define POWER_WIFI_PASSWORD "TEST_PASSWORD"\n')
            local = macros()
            self.assertEqual(local['POWER_WIFI_SSID'], '"TEST_NETWORK"')
            self.assertEqual(local['POWER_WIFI_PASSWORD'], '"TEST_PASSWORD"')
            self.assertEqual(local['COORD_SAMPLE_PERIOD_MS'], '200')

    @unittest.skipUnless(shutil.which('git'), 'requires git')
    def test_git_ignores_local_credentials_and_generated_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            subprocess.run(['git', 'init', '-q', str(path)], check=True)
            shutil.copy2(ROOT / '.gitignore', path / '.gitignore')
            for name in ('firmware/power_deck/main/Inc/deck_config.local.h',
                         'firmware/power_deck/build/Power_Deck.bin',
                         'apps/power_deck_monitor/coords.csv',
                         'apps/power_deck_monitor/tools/__pycache__/coord_gui.pyc'):
                result = subprocess.run(['git', '-C', str(path), 'check-ignore', '--no-index', '-q', name])
                self.assertEqual(result.returncode, 0, name)
            for name in ('firmware/power_deck/main/Inc/deck_config.local.example.h',
                         'firmware/power_deck/sdkconfig', 'apps/power_deck_monitor/launch_gui.py'):
                result = subprocess.run(['git', '-C', str(path), 'check-ignore', '--no-index', '-q', name])
                self.assertEqual(result.returncode, 1, name)

    @unittest.skipUnless(shutil.which('bash'), 'requires bash; run in WSL on Windows')
    def test_mac_launchers_resolve_after_move_from_other_cwd(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            fake = path / 'python3'
            fake.write_text('#!' + sys.executable + '\n' + '''import json, pathlib, sys
if len(sys.argv) > 1 and sys.argv[1] == '-c':
    raise SystemExit(0)
entry = pathlib.Path(sys.argv[1])
if not entry.is_file():
    raise SystemExit(2)
print(json.dumps({'entry':str(entry.resolve()),'args':sys.argv[2:]}))
''')
            fake.chmod(0o755)
            env = dict(os.environ, PATH=str(path) + os.pathsep + os.environ.get('PATH', ''))
            for launcher in (APP / '启动坐标上位机.command', APP / 'Power Deck 坐标监测.app/Contents/MacOS/PowerDeck'):
                stdout = subprocess.check_output([shutil.which('bash'), str(launcher), '--demo'], cwd=path, env=env, text=True)
                result = json.loads(stdout)
                self.assertEqual(result['entry'], str((APP / 'launch_gui.py').resolve()))
                self.assertEqual(result['args'], ['--demo'])


if __name__ == '__main__':
    unittest.main()
