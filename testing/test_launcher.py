import os
import shutil
import sys
import tempfile
import unittest

import launcher


class TestLauncher(unittest.TestCase):
    wiki = 'https://wiki.example/api.php'
    dump_prefix = 'wikiexample-20000101'
    dump_directory = dump_prefix + '-wikidump'

    def setUp(self):
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(directory)

        with open('wikis.txt', 'w') as wikis:
            wikis.write(self.wiki + '\n')
        self.addCleanup(setattr, sys, 'argv', sys.argv)
        sys.argv = ['launcher.py', 'wikis.txt']

        self.subprocess_call = launcher.subprocess.call
        self.addCleanup(setattr, launcher.subprocess, 'call',
                        self.subprocess_call)
        self.addCleanup(setattr, launcher.time, 'sleep', launcher.time.sleep)
        launcher.subprocess.call = self.run_command
        launcher.time.sleep = lambda seconds: None
        self.download = None
        self.archive_commands = []

    def write_dump(self):
        os.mkdir(self.dump_directory)
        filename = self.dump_prefix + '-history.xml'
        with open(os.path.join(self.dump_directory, filename), 'w') as dump:
            dump.write(self.history)

    def run_command(self, command, shell):
        if not shell:
            self.assertEqual(command[:2], ['python2', 'dumpgenerator.py'])
            self.download = command
            if '--resume' not in command:
                self.write_dump()
            return self.download_status
        if isinstance(command, list) and command[0].startswith('tail '):
            return self.subprocess_call(command, shell=shell)
        if isinstance(command, str) and command.startswith('7z a '):
            self.archive_commands.append(command)
        return 0

    def run_launcher(self, status, resume=False, complete_xml=True):
        self.download_status = status
        self.history = '<mediawiki>\n'
        if complete_xml:
            self.history += '</mediawiki>\n'
        if resume:
            self.write_dump()

        launcher.main()

        self.assertIsNotNone(self.download)
        self.assertEqual('--resume' in self.download, resume)
        self.assertTrue(os.path.isdir(self.dump_directory))

    def test_failed_fresh_download_with_complete_xml_is_not_archived(self):
        self.run_launcher(status=1)
        self.assertEqual(self.archive_commands, [])

    def test_successful_fresh_download_with_complete_xml_is_archived(self):
        self.run_launcher(status=0)
        self.assertEqual(len(self.archive_commands), 2)

    def test_failed_resume_with_complete_xml_is_not_archived(self):
        self.run_launcher(status=1, resume=True)
        self.assertEqual(self.archive_commands, [])

    def test_successful_download_with_incomplete_xml_is_not_archived(self):
        self.run_launcher(status=0, complete_xml=False)
        self.assertEqual(self.archive_commands, [])
