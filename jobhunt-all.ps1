#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Alias for unified entry point: deep sweep mode (browser research + ATS + LLM + email).
    Requires /jobhunt-research skill run first to generate the browser CSV.
#>
param(
    [switch]$NoSend,
    [switch]$Mock,
    [int]$Limit = 0,
    [string]$Scorer = 'keyword',
    [string]$BrowserCsv,
    [switch]$NoAts
)

# Pass through to unified script
.\jobhunt.ps1 -Mode all -NoSend:$NoSend -Mock:$Mock -Limit $Limit -Scorer $Scorer -BrowserCsv $BrowserCsv -NoAts $NoAts