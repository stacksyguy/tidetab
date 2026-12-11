import unittest, sys, types, importlib.util
from unittest.mock import Mock, patch
from pathlib import Path

class PasswordDialogTests(unittest.TestCase):
    def test_dialog_uses_widget_field(self):
        class Widget(Mock):
            def __init__(self, *args, **kwargs): super().__init__()
        class Layout:
            def __init__(self, parent): pass
            def addRow(self, *args):
                if len(args)==2 and isinstance(args[1],str): raise TypeError('field must be widget')
        class Edit(Widget):
            EchoMode=types.SimpleNamespace(Password=1)
        class Buttons(Widget):
            StandardButton=types.SimpleNamespace(Save=1,Cancel=2)
        dialog=Widget()
        widgets=types.SimpleNamespace(QDialog=Mock(return_value=dialog),QFormLayout=Layout,QLineEdit=Edit,QDialogButtonBox=Buttons,QMessageBox=Mock(),QLabel=Widget)
        mods={'PyQt6.QtWidgets':widgets,'PyQt6.QtCore':types.SimpleNamespace(Qt=types.SimpleNamespace(TextFormat=types.SimpleNamespace(PlainText=0))),'PyQt6.QtWebEngineCore':types.SimpleNamespace(QWebEngineScript=Mock()),'platform_support':types.SimpleNamespace(secret=Mock())}
        with patch.dict(sys.modules,mods):
            spec=importlib.util.spec_from_file_location('password_tools_test',Path(__file__).resolve().parents[1]/'password_tools.py')
            m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
            m.read_credential=Mock(return_value=None)
            obj=m.PasswordTools();obj._password_target=lambda: (Mock(),'https://example.com','id')
            obj.manage_password()
            dialog.exec.assert_called_once()
            widgets.QMessageBox.warning.assert_not_called()
            widgets.QDialog.side_effect=TypeError('test')
            obj.manage_password()
            widgets.QMessageBox.warning.assert_called_once()
