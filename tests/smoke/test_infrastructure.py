"""
インフラスモークテスト: IaC テンプレートと .gitignore の静的確認
"""
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent.parent


class CfnLoader(yaml.SafeLoader):
    """CloudFormation の短縮タグ（!Sub, !Ref 等）を許容する SafeLoader"""


def _construct_cfn_tag(loader, tag_suffix, node):
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    return loader.construct_mapping(node)


CfnLoader.add_multi_constructor("!", _construct_cfn_tag)


def load_template() -> dict:
    return yaml.load((ROOT / "template.yaml").read_text(), Loader=CfnLoader)


def iter_functions(template: dict):
    for name, resource in template.get("Resources", {}).items():
        if resource.get("Type") == "AWS::Serverless::Function":
            yield name, resource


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
        for name, resource in iter_functions(load_template()):
            memory = resource.get("Properties", {}).get("MemorySize", 128)
            assert memory <= 512, f"Lambda '{name}' のメモリ ({memory} MB) が 512 MB を超えています"

    def test_lambda_timeout_is_29_seconds(self):
        # ADR-1: API Gateway の30秒ハードリミットの内側に収める
        for name, resource in iter_functions(load_template()):
            timeout = resource.get("Properties", {}).get("Timeout")
            assert timeout == 29, f"Lambda '{name}' のタイムアウト ({timeout}) が 29 秒ではありません"

    def test_api_gateway_is_http_api_type(self):
        template = load_template()
        http_apis = [
            name for name, resource in template.get("Resources", {}).items()
            if resource.get("Type") == "AWS::Serverless::HttpApi"
        ]
        assert http_apis, "HTTP API 型の API Gateway が定義されていません"

    def test_log_retention_is_7_days(self):
        template = load_template()
        for name, resource in template.get("Resources", {}).items():
            if resource.get("Type") == "AWS::Logs::LogGroup":
                retention = resource.get("Properties", {}).get("RetentionInDays")
                assert retention == 7, f"CloudWatch ログ '{name}' の保持期間が 7 日ではありません"
