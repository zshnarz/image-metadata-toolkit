"""Tests for image_metadata.rename."""

from pathlib import Path

from PIL import Image

from image_metadata.rename import build_filename, execute_renames, parse_template, plan_renames


class TestParseTemplate:
    def test_extracts_placeholders(self):
        result = parse_template("{date}_{make}_{model}_{seq}")
        assert result == ["date", "make", "model", "seq"]

    def test_no_placeholders(self):
        assert parse_template("static_name") == []


class TestBuildFilename:
    def test_basic_template(self):
        camera = {
            "make": "Canon",
            "model": "EOS R5",
            "captured_at": "2025-06-15T14:30:00",
        }
        image = {"width": 4000, "height": 3000}
        name = build_filename("{date}_{make}_{model}_{seq}", camera, image, 1, ".jpg")
        assert "2025-06-15" in name
        assert "Canon" in name
        assert "EOS_R5" in name
        assert "0001" in name
        assert name.endswith(".jpg")

    def test_missing_metadata_uses_unknown(self):
        name = build_filename("{make}_{seq}", {}, {}, 5, ".png")
        assert "unknown" in name
        assert "0005" in name
        assert name.endswith(".png")


class TestPlanRenames:
    def test_generates_operations(self, tmp_path: Path):
        for i in range(3):
            p = tmp_path / f"img_{i}.jpg"
            Image.new("RGB", (10, 10)).save(p, format="JPEG")

        ops = plan_renames(
            inputs=[str(tmp_path)],
            template="{seq}",
            recursive=False,
        )
        assert len(ops) == 3
        assert all("source" in op and "destination" in op for op in ops)


class TestExecuteRenames:
    def test_renames_files(self, tmp_path: Path):
        src = tmp_path / "original.txt"
        src.write_text("content")
        dst = tmp_path / "renamed.txt"

        ops = [{"source": str(src), "destination": str(dst)}]
        completed = execute_renames(ops)
        assert len(completed) == 1
        assert dst.exists()
        assert not src.exists()

    def test_skips_same_path(self, tmp_path: Path):
        f = tmp_path / "same.txt"
        f.write_text("content")

        ops = [{"source": str(f), "destination": str(f)}]
        completed = execute_renames(ops)
        assert len(completed) == 0
        assert f.exists()
