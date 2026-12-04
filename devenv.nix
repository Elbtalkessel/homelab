{ pkgs, ... }:

{
  dotenv.enable = true;

  packages = with pkgs; [
    butane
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
  };
}
