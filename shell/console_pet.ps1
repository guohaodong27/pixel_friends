# console_pet PowerShell 集成（pet init --install 会自动追加到 $PROFILE.CurrentUserAllHosts）
# >>> console_pet >>>
# 像素朋友 (Pixel Friends) PowerShell 集成：提示符宠物段 + 未读留言
if (-not ("ConsolePet.VT" -as [type])) {
    try {
        Add-Type -Name VT -Namespace ConsolePet -MemberDefinition @"
[DllImport("kernel32.dll")] public static extern IntPtr GetStdHandle(int n);
[DllImport("kernel32.dll")] public static extern bool GetConsoleMode(IntPtr h, out uint m);
[DllImport("kernel32.dll")] public static extern bool SetConsoleMode(IntPtr h, uint m);
"@
        $h = [ConsolePet.VT]::GetStdHandle(-11); $m = [uint32]0
        if ([ConsolePet.VT]::GetConsoleMode($h, [ref]$m)) {
            [ConsolePet.VT]::SetConsoleMode($h, $m -bor 4) | Out-Null   # ENABLE_VIRTUAL_TERMINAL_PROCESSING
        }
    } catch {}
}
if (-not (Test-Path Function:\global:console_pet_orig_prompt)) {
    if (Test-Path Function:\global:prompt) {
        Copy-Item Function:\global:prompt Function:\global:console_pet_orig_prompt
    } else {
        function global:console_pet_orig_prompt {
            "PS $($executionContext.SessionState.Path.CurrentLocation)$('>' * ($nestedPromptLevel + 1)) "
        }
    }
}
function global:prompt {
    if (Get-Command pet -ErrorAction SilentlyContinue) {
        pet notify 2>$null
        $seg = (pet prompt 2>$null | Out-String).TrimEnd()
        if ($seg) { return "$seg $(console_pet_orig_prompt)" }
    }
    console_pet_orig_prompt
}
if (Get-Command pet -ErrorAction SilentlyContinue) { pet welcome --first 2>$null }
# <<< console_pet <<<
