from homelab import main


def test_main(capsys):
    main()
    assert capsys.readouterr().out == "Hello from homelab!\n"
