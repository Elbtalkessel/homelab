{ pkgs, ... }:

{
  dotenv.enable = true;

  packages = with pkgs; [
    butane
    git
  ];

  enterShell = ''
    export PATH="$DEVENV_ROOT/bin:$PATH"
  '';

  languages = {
    python = {
      enable = true;
      uv.enable = true;
      venv.enable = true;
    };
  };

  git-hooks.hooks = {
    check-butane = {
      enable = true;
      name = "Check butane";
      entry = "bu-check";
      files = "butane/.*\\.(yaml|yml|bu)$";
      pass_filenames = true;
    };
    src-typecheck = {
      enable = true;
      name = "Typecheck python";
      entry = "uv run ty check .";
      files = "(src|tests)/.*";
      pass_filenames = false;
    };
    src-lint = {
      enable = true;
      name = "Lint python";
      entry = "uv run ruff check src tests";
      files = "(src|tests)/.*";
      pass_filenames = false;
    };
    src-format = {
      enable = true;
      name = "Check python format";
      entry = "uv run ruff format --check src tests";
      files = "(src|tests)/.*";
      pass_filenames = false;
    };
    src-test = {
      enable = true;
      name = "Test python";
      entry = "uv run pytest --cov=src tests";
      files = "(src|tests)/.*";
      pass_filenames = false;
    };
  };
}
