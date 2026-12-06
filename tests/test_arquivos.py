from donna.cli import main


def test_arquivos_so_lista_subpasta_local_quando_ligado(tmp_path, monkeypatch, capsys):
    home = tmp_path / "casa"
    pasta = home / "documentos"
    pasta.mkdir(parents=True)
    (pasta / "acme.txt").write_text("Alex Exemplo", encoding="utf-8")
    (pasta / "atalho.txt").symlink_to(tmp_path / "externo.txt")
    (tmp_path / "externo.txt").write_text("externo", encoding="utf-8")
    (home / "fora").symlink_to(tmp_path, target_is_directory=True)

    monkeypatch.delenv("DONNA_ARQUIVOS", raising=False)
    assert main(["arquivos", "--pasta", "documentos"]) == 0
    assert capsys.readouterr().out == ""
    monkeypatch.setenv("DONNA_ARQUIVOS", "on")
    assert main(["arquivos", "--pasta", "documentos"]) == 0
    assert capsys.readouterr().out == "acme.txt\n"
    assert main(["arquivos", "--pasta", "fora"]) == 2
