//! Windows: the icon, name and version that Explorer shows, and what kind of app this is.
fn main() {
    println!("cargo:rerun-if-changed=packaging/modhub.ico");
    println!("cargo:rerun-if-changed=build.rs");
    #[cfg(windows)]
    {
        let v = env!("CARGO_PKG_VERSION");
        let mut r = winresource::WindowsResource::new();
        r.set_icon("packaging/modhub.ico").set("ProductName", "ModHub").set("CompanyName", "ModHub").set("InternalName", "ModHub").set("OriginalFilename", "ModHub.exe")
            .set("FileDescription", "ModHub - installs your Minecraft mods into any version").set("LegalCopyright", "ModHub contributors. Open source: github.com/stefantay25-ux/modhub")
            .set_manifest(&format!(r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <assemblyIdentity type="win32" name="ModHub.ModHub" version="{v}.0" processorArchitecture="*"/>
  <description>ModHub - installs your Minecraft mods into any Minecraft version</description>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security></trustInfo>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application><supportedOS Id="{{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}}"/></application></compatibility>
  <application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings>
    <dpiAwareness xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">PerMonitorV2</dpiAwareness>
    <longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware>
  </windowsSettings></application>
</assembly>"#));
        r.compile().expect("the Windows details couldn't be added");
    }
}
