# console_pet zsh 集成（pet init --install 会自动追加到 ~/.zshrc）
setopt PROMPT_SUBST
PROMPT='$(pet prompt 2>/dev/null) '"$PROMPT"
console_pet_precmd() { pet notify 2>/dev/null }
precmd_functions+=(console_pet_precmd)
# 终端启动时显示宠物（可替代 pokemon-colorscripts）
command -v pet >/dev/null && pet show 2>/dev/null
