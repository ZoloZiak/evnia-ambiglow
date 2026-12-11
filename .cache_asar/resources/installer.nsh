
!macro preInit
  ${ifNot} ${isUpdated}
    ReadRegStr $0 HKCU "${INSTALL_REGISTRY_KEY}" "InstallLocation"
    ${If} "$0" == ""
      SetRegView 64
      #WriteRegExpandStr HKLM "${INSTALL_REGISTRY_KEY}" InstallLocation "C:\Precision Center"
      WriteRegExpandStr HKCU "${INSTALL_REGISTRY_KEY}" InstallLocation "C:\Precision Center"
      SetRegView 32
      #WriteRegExpandStr HKLM "${INSTALL_REGISTRY_KEY}" InstallLocation "C:\Precision Center"
      WriteRegExpandStr HKCU "${INSTALL_REGISTRY_KEY}" InstallLocation "C:\Precision Center"
    ${EndIf}
  ${endIf}

!macroend

!macro RunApp
  ${StdUtils.ExecShellAsUser} $0 "$launchLink" "open" ""
!macroend

!macro customInit
  ; SetSilent silent
  # 不需要删除注册表，如果删除会出现，点击安装，然后取消不下一步，会导致系统卸载软件列表中找不到Precision Center软件
	# DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\3ddc912e-b8a0-5f97-a936-cac905df7796"
!macroend

!macro customInstall
  ; !insertmacro microsoftDownload
  ${if} ${isUpdated}
    !insertmacro RunApp
    !insertmacro quitSuccess
  ${endIf}
!macroend

!macro customInstallMode
  StrCpy $isForceCurrentInstall "1"
  # set $isForceMachineInstall or $isForceCurrentInstall
  # to enforce one or the other modes.
  #set $isForceMachineInstall
!macroend

!macro customUnInit
	SetSilent silent
  StrCpy $1 "${PRODUCT_FILENAME}.exe"
  nsProcess::_FindProcess "$1"
  Pop $R0
  ${If} $R0 = 0
    nsProcess::_KillProcess "$1"
    Sleep 500
  ${EndIf}
!macroend

!macro microsoftDownload
  ########################
  # Check Dotnet Runtime #
  ########################

	Var /GLOBAL MainProgramName
	Var /GLOBAL TempOutPath
	Var /GLOBAL DotnetDesktopPath
	Var /GLOBAL DotnetASPPath
	Var /GLOBAL DownloadFileName

	StrCpy $MainProgramName PCenter
	StrCpy $TempOutPath "$TEMP\$MainProgramName"

	# 32位64位有区别，目前只处理32位系统，因为程序是输出32位包{64位是$PROGRAMFILES64}
	StrCpy $DotnetDesktopPath "$PROGRAMFILES32\dotnet\shared\Microsoft.WindowsDesktop.App\3.1.*"
	StrCpy $DotnetASPPath "$PROGRAMFILES32\dotnet\shared\Microsoft.AspNetCore.App\3.1.*"

	; MessageBox MB_OK "$TempOutPath"
	# 覆盖文件选项
	SetOverwrite ifnewer

	# 设置输出目录
	SetOutPath "$TempOutPath"

  CheckDependPackages:

    ;--------------------;
    ; Check .NET Desktop ;
    ;--------------------;
    ${If} ${FileExists} "$DotnetDesktopPath"
      Goto DownloadDotnetDesktopEnd
    ${EndIf}

  DownloadDotnetDesktop:
		StrCpy $DownloadFileName "windowsdesktop-runtime-3.1.32-win-x86.exe"
		NSISdl::download /TIMEOUT=7500 /NOIEPROXY 'https://download.visualstudio.microsoft.com/download/pr/3f353d2c-0431-48c5-bdf6-fbbe8f901bb5/542a4af07c1df5136a98a1c2df6f3d62/$DownloadFileName' '$TempOutPath\$DownloadFileName'
		Pop $0 # 取出下载返回参数
		StrCmp $0 "success" 0 +4  #如果下载返回参数不是success，往下数4行执行，即MessageBox...
		ExecWait '$TempOutPath\$DownloadFileName /quiet /norestart' $R1
		Delete "$TempOutPath\$DownloadFileName"
		Goto DownloadDotnetDesktopEnd
		MessageBox MB_ICONEXCLAMATION|MB_YESNO "Download .NET Core 3.1 Desktop Runtime fail, retry?" IDNO DownloadFail
		Goto DownloadDotnetDesktop

  DownloadDotnetDesktopEnd:
    ;---------------;
    ; Check ASP.NET ;
    ;---------------;
    ${If} ${FileExists} "$DotnetASPPath"
      Goto DownloadDotnetASPEnd
    ${EndIf}

  DownloadDotnetASP:
		StrCpy $DownloadFileName "aspnetcore-runtime-3.1.32-win-x86.exe"
		NSISdl::download /TIMEOUT=7500 /NOIEPROXY 'https://download.visualstudio.microsoft.com/download/pr/63b482d2-04b2-4dd4-baaf-d1e78de80738/40321091c872f4e77337b68fc61a5a07/$DownloadFileName' '$TempOutPath\$DownloadFileName'
		Pop $0
		StrCmp $0 "success" 0 +4
		ExecWait '$TempOutPath\$DownloadFileName /quiet /norestart' $R1
		Delete "$TempOutPath\$DownloadFileName"
		Goto DownloadDotnetASPEnd
		MessageBox MB_ICONEXCLAMATION|MB_YESNO "Download ASP.NET Core 3.1 Runtime fail, retry?" IDNO DownloadFail
		Goto DownloadDotnetASP

  DownloadDotnetASPEnd:
    Goto DownloadEnd

  DownloadFail:
      MessageBox MB_ICONSTOP|MB_RETRYCANCEL "You should install $\".NET Core 3.1 Desktop Runtime (v3.1.32) (x86)$\" and $\"ASP.NET Core 3.1 Runtime (v3.1.32) (x86)$\" to run $mainProgramName! Retry or install manual." IDRETRY CheckDependPackages
      Abort

  DownloadEnd:
    SetOutPath "$INSTDIR"
  ############################
  # Check Dotnet Runtime End #
  ############################
!macroend
