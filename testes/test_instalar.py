"""O instalador, sem baixar nada."""
import io
import zipfile

import instalar


def test_motor_vem_do_zip_e_mantem_os_modelos(tmp_path, monkeypatch):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("ComfyUI-1/main.py", "print()")
        z.writestr("ComfyUI-1/comfy/a.py", "")
    monkeypatch.setattr(instalar, "baixar", lambda url, destino: destino.write_bytes(b.getvalue()))
    motor = tmp_path / "motor"
    (motor / "models").mkdir(parents=True)
    (motor / "models" / "grande.safetensors").write_text("x")
    instalar.por_motor(motor)
    assert (motor / "main.py").exists() and (motor / "comfy" / "a.py").exists()
    assert (motor / "models" / "grande.safetensors").exists()
    assert [p.name for p in tmp_path.iterdir()] == ["motor"]


def test_avisa_computador_fraco():
    assert instalar.avisos(12, 32, True) == [] == instalar.avisos(7.9, 16, False)
    assert len(instalar.avisos(6, 16, True)) == 2
    assert instalar.avisos(12, 0, True) == []  # não deu para saber a memória


def test_pergunta_ate_entender(monkeypatch):
    respostas = iter(["", "x", "2"])
    monkeypatch.setattr("builtins.input", lambda _: next(respostas))
    assert instalar.quer_personagens()


def test_sem_placa_nvidia(monkeypatch):
    def nao_tem(*_, **__):
        raise FileNotFoundError
    monkeypatch.setattr(instalar.subprocess, "run", nao_tem)
    assert instalar.video_gb() == 0
    assert instalar.memoria_gb() > 0
