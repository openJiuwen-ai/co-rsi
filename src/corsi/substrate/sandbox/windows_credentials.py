# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Create and check the Windows directory that contains local Broker credentials."""

import os

from corsi.substrate.process.command import run

# DirectoryInfo.Create(DirectorySecurity) installs the protected ACL at creation.
# SYSTEM and Administrators are Windows privileged principals.
_CHECK = (
    r"""
$ErrorActionPreference = 'Stop'
$sidType = [System.Security.Principal.SecurityIdentifier]
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$allowed = @($user.Value, 'S-1-5-18', 'S-1-5-32-544')
$trustedOwners = $allowed + @('S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464')
"""
    "$mutable = [System.Security.AccessControl.FileSystemRights]"
    "'Delete,DeleteSubdirectoriesAndFiles,ChangePermissions,TakeOwnership'\n"
    r"""$root = [IO.DirectoryInfo]::new($env:CORSI_ACL_PATH)
if ($root.FullName -notmatch '^[A-Za-z]:\\') { throw 'A local drive is required' }
$drive = [IO.DriveInfo]::new($root.Root.FullName)
if ($drive.DriveType -ne [IO.DriveType]::Fixed) { throw 'A fixed local drive is required' }
for ($parent = $root; $null -ne $parent; $parent = $parent.Parent) {
    if (!$parent.Exists) { continue }
    if ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Reparse point' }
    if ($parent.FullName -eq $root.FullName) { continue }
    $parentAcl = Get-Acl -LiteralPath $parent.FullName
    if ($parentAcl.GetOwner($sidType).Value -notin $trustedOwners) { throw 'Untrusted directory owner' }
    $rules = $parentAcl.GetAccessRules($true, $true, $sidType)
    if ($rules.Count -eq 0) { throw 'Missing ancestor ACL' }
    foreach ($rule in $rules) {
        if ($rule.AccessControlType -eq 'Allow' -and
            $rule.IdentityReference.Value -notin $trustedOwners -and
            !($rule.PropagationFlags -band [System.Security.AccessControl.PropagationFlags]::InheritOnly) -and
            ($rule.FileSystemRights -band $mutable)) { throw 'Unsafe ancestor permissions' }
    }
}
if (!$root.Exists -and $env:CORSI_ACL_CREATE -eq '1') {
    if ([IO.File]::Exists($root.FullName)) { throw 'Expected a directory' }
    if (!$root.Parent.Exists) { throw 'Create the parent directory first' }
    $acl = [System.Security.AccessControl.DirectorySecurity]::new()
    $acl.SetOwner($user)
    $acl.SetAccessRuleProtection($true, $false)
    foreach ($value in $allowed) {
        $rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
"""
    "            [System.Security.Principal.SecurityIdentifier]::new($value), 'FullControl', "
    "'ContainerInherit,ObjectInherit', 'None', 'Allow')\n"
    r"""        $acl.AddAccessRule($rule)
    }
    $root.Create($acl)
    $root.Refresh()
    if (!$root.Exists) { throw 'Credential directory creation failed' }
}
function Confirm-Private($item) {
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'Reparse points are not allowed'
    }
    $acl = Get-Acl -LiteralPath $item.FullName
    if ($acl.GetOwner($sidType).Value -ne $user.Value) { throw 'Unexpected owner' }
    if ($item.FullName -eq $root.FullName -and !$acl.AreAccessRulesProtected) {
        throw 'Inherited permissions are not allowed on the credential directory'
    }
    $rules = $acl.GetAccessRules($true, $true, $sidType)
    if ($rules.Count -eq 0) { throw 'Missing credential ACL' }
    foreach ($rule in $rules) {
        if ($rule.AccessControlType -eq 'Allow' -and $rule.IdentityReference.Value -notin $allowed) {
            throw 'Unexpected access grant'
        }
    }
}
if ($root.Exists) {
    Confirm-Private $root
    foreach ($item in Get-ChildItem -LiteralPath $root.FullName -Force -Recurse) {
        Confirm-Private $item
    }
} elseif ([IO.File]::Exists($root.FullName)) {
    throw 'Expected a directory'
}
"""
)


def private_directory(path, *, probe):
    result = run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _CHECK],
        env=dict(os.environ, CORSI_ACL_PATH=str(path), CORSI_ACL_CREATE="0" if probe else "1"),
        timeout=15,
    )
    if result["timed_out"] or result["code"]:
        raise RuntimeError(
            "CORSI_RUNTIME_DIR requires a private directory on a local drive, "
            "owned by the current user with access restricted to that user, SYSTEM and Administrators."
        )
