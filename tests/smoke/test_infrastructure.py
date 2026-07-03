"""
インフラスモークテスト: IaC テンプレートと .gitignore の静的確認
"""
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent.parent


class TestGitignore:
    REQUIRED_ENTRIES = [".env", "*.pem", "*.key", "*credentials*"]

    def test_gitignore_exists(self):
        assert (ROOT / ".gitignore").exists(), ".gitignore が存在しません"

    @pytest.mark.parametrize("entry", REQUIRED_ENTRIES)
    def test_gitignore_contains_required_entry(self, entry):
        content = (ROOT / ".gitignore").read_text()
        assert entry in content, f".gitignore に '{entry}' が含まれていません"


class TestSAMTemplate:
    def test_template_exists(self):
        assert (ROOT / "template.yaml").exists(), "template.yaml が存在しません"

    def test_lambda_memory_within_limit(self):
        import yaml
        template = yaml.safe_load((ROOT / "template.yaml").read_text())
        resources = template.get("Resources", {})
        for name, resource in resources.items():
            if resource.get("Type") == "AWS::Serverless::Function":
                memory = resource.get("Properties", {}).get("MemorySize", 128)
                assert memory <= 512, f"Lambda '{name}' のメモリ ({memory} MB) が 512 MB を超えています"

    def test_log_retention_is_7_days(self):
        import yaml
        template = yaml.safe_load((ROOT / "template.yaml").read_text())
        resources = template.get("Resources", {})
        for name, resource in resources.items():
            if resource.get("Type") == "AWS::Logs::LogGroup":
                retention = resource.get("Properties", {}).get("RetentionInDays")
                assert retention == 7, f"CloudWatch ログ '{name}' の保持期間が 7 日ではありません"
