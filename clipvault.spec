%global upstream_name ClipVault

Name:           clipvault
Version:        1.1.0
Release:        1%{?dist}
Summary:        Self-hosted LAN clipboard and file drop client for KDE Plasma 6
License:        MIT
URL:            https://github.com/jpeterson42410/%{upstream_name}
Source0:        %{url}/archive/v%{version}/%{upstream_name}-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  desktop-file-utils
Requires:       hicolor-icon-theme
Requires:       plasma-workspace
Requires:       python3
Recommends:     wl-clipboard

%description
ClipVault is a self-hosted LAN clipboard and instant file drop inbox. This
package installs the native KDE Plasma 6 panel widget, a universal Linux
desktop launcher, and the optional clipvault-sync command-line helper for
mirroring your system clipboard with a ClipVault server.

%prep
%autosetup -n %{upstream_name}-%{version}

%build
# Pure QML/Python/Bash package; no compilation required.

%install
# KDE Plasma 6 widget
install -d %{buildroot}%{_datadir}/plasma/plasmoids/org.clipvault.plasmoid
cp -a plasmoid/. %{buildroot}%{_datadir}/plasma/plasmoids/org.clipvault.plasmoid/
find %{buildroot}%{_datadir}/plasma/plasmoids/org.clipvault.plasmoid \
    \( -name '__pycache__' -o -name '*.pyc' \) -exec rm -rf {} +

# Universal Linux launcher & optional clipboard auto-sync CLI
install -Dm0755 linux/clipvault-desktop.sh %{buildroot}%{_bindir}/clipvault-desktop
sed -i '1s|^#!/usr/bin/env bash$|#!/usr/bin/bash|' %{buildroot}%{_bindir}/clipvault-desktop

install -Dm0755 agent/clipvault_sync.py %{buildroot}%{_bindir}/clipvault-sync
sed -i '1s|^#!/usr/bin/env python3$|#!/usr/bin/python3|' %{buildroot}%{_bindir}/clipvault-sync

# Icon & desktop launcher
install -d %{buildroot}%{_datadir}/icons/hicolor/scalable/apps
ln -s ../../../../plasma/plasmoids/org.clipvault.plasmoid/contents/images/clipvault.svg \
    %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/clipvault.svg

install -d %{buildroot}%{_datadir}/applications
cat <<'EOF' > %{buildroot}%{_datadir}/applications/clipvault.desktop
[Desktop Entry]
Type=Application
Name=ClipVault
Comment=Self-hosted LAN Clipboard & Instant File Drop Inbox
Exec=clipvault-desktop
Icon=clipvault
Terminal=false
Categories=Utility;Network;
EOF

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/clipvault.desktop

%files
%license LICENSE
%doc README.md
%{_bindir}/clipvault-desktop
%{_bindir}/clipvault-sync
%{_datadir}/applications/clipvault.desktop
%{_datadir}/icons/hicolor/scalable/apps/clipvault.svg
%{_datadir}/plasma/plasmoids/org.clipvault.plasmoid/

%changelog
* Wed Dec 30 2026 Jpeterson42410 <Jpeterson42410@users.noreply.github.com> - 1.1.0-1
- Initial Fedora COPR RPM package for ClipVault
