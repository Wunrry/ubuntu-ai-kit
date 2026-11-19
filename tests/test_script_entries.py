"""入口复制回归测试；用替身主脚本验证参数，不执行安装或请求 sudo。"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
ENTRIES = {
    **{f'install-{name}.sh': ['install', name] for name in
       ('all', 'base', 'driver', 'isaacsim', 'ollama', 'realtime', 'whisper', 'yolo')},
    **{f'test-{name}.sh': ['test', name] for name in
       ('all', 'base', 'driver', 'isaacsim', 'microphone', 'ollama', 'realtime', 'whisper', 'yolo')},
    **{f'start-{name}.sh': ['run', name] for name in
       ('isaacsim', 'realtime', 'whisper', 'yolo')},
    'doctor.sh': ['doctor'],
    'check-isaacsim.sh': ['check-isaacsim'],
}


class ScriptEntryTests(unittest.TestCase):
    def test_all_scripts_are_regular_files(self):
        for script in (ROOT / 'scripts').glob('*.sh'):
            with self.subTest(script=script.name):
                self.assertFalse(script.is_symlink(), f'{script.name} must not be a symbolic link')
                self.assertTrue(script.is_file())

    def test_copied_entries_forward_arguments_without_execute_permission(self):
        with tempfile.TemporaryDirectory(prefix='ai-kit-copy-') as directory:
            copied_root = Path(directory) / '复制 测试 kit'
            scripts = copied_root / 'scripts'
            scripts.mkdir(parents=True)
            # 主脚本也不需要可执行权限：入口应显式通过 bash 调用。
            main = copied_root / 'kit.sh'
            main.write_text("#!/usr/bin/env bash\nprintf '%s\\0' \"$@\"\n")
            main.chmod(0o644)
            arguments = ['--device', 'cpu', '中文 空格.wav', '', 'literal $HOME *', '--experimental']
            for name, prefix in ENTRIES.items():
                with self.subTest(script=name):
                    source = ROOT / 'scripts' / name
                    self.assertFalse(source.is_symlink())
                    copied = scripts / name
                    shutil.copyfile(source, copied)
                    copied.chmod(0o644)
                    result = subprocess.run(
                        ['bash', str(copied), *arguments], cwd=directory,
                        capture_output=True, check=True, timeout=5,
                    )
                    actual = result.stdout.decode().split('\0')[:-1]
                    self.assertEqual(actual, prefix + arguments)


if __name__ == '__main__':
    unittest.main()
