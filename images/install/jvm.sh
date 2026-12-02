#!/usr/bin/env bash
# Temurin JDK, Gradle (the kotlin target) and JRuby (the jruby target).
set -euo pipefail
: "${JAVA_VERSION:?}" "${GRADLE_VERSION:?}" "${JRUBY_VERSION:?}"
work=$(mktemp -d)
mkdir -p /opt/jdk /opt/jruby
curl -fsSL "https://api.adoptium.net/v3/binary/latest/${JAVA_VERSION}/ga/linux/x64/jdk/hotspot/normal/eclipse" \
  | tar -xz -C /opt/jdk --strip-components=1
curl -fsSL "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" -o "$work/gradle.zip"
unzip -q "$work/gradle.zip" -d "$work" && mv "$work/gradle-${GRADLE_VERSION}" /opt/gradle
curl -fsSL "https://repo1.maven.org/maven2/org/jruby/jruby-dist/${JRUBY_VERSION}/jruby-dist-${JRUBY_VERSION}-bin.tar.gz" \
  | tar -xz -C /opt/jruby --strip-components=1
rm -rf "$work"
/opt/jdk/bin/java -version; JAVA_HOME=/opt/jdk /opt/gradle/bin/gradle --version -q | head -3
JAVA_HOME=/opt/jdk PATH=/opt/jdk/bin:$PATH /opt/jruby/bin/jruby --version
