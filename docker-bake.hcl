# Builds every image. Use scripts/build, which loads versions.env first:
#   scripts/build                 every image, loaded into the local Docker
#   scripts/build base go         just those
variable "IMAGE" { default = "ghcr.io/baron-hines/roundhouse-devcontainer" }
variable "SHA" { default = "" }

variable "RUST_TOOLCHAIN" {}
variable "RUBY_VERSION" {}
variable "NODE_VERSION" {}
variable "SPINEL_COMMIT" {}
variable "RAILS_VERSION" {}
variable "SEQUEL_VERSION" {}
variable "MONGODB_VERSION" {}
variable "GO_VERSION" {}
variable "PYTHON_VERSION" {}
variable "OTP_VERSION" {}
variable "ELIXIR_VERSION" {}
variable "CRYSTAL_VERSION" {}
variable "JAVA_VERSION" {}
variable "GRADLE_VERSION" {}
variable "JRUBY_VERSION" {}
variable "DOTNET_VERSION" {}
variable "SWIFT_VERSION" {}

function "tags" {
  params = [name]
  result = SHA == "" ? ["${IMAGE}:${name}"] : ["${IMAGE}:${name}", "${IMAGE}:${name}-${SHA}"]
}

group "default" {
  targets = ["base", "go", "python", "elixir", "crystal", "jvm", "dotnet", "swift", "all"]
}

target "base" {
  context    = "."
  dockerfile = "images/base/Dockerfile"
  tags       = tags("base")
  args = {
    RUST_TOOLCHAIN  = RUST_TOOLCHAIN
    RUBY_VERSION    = RUBY_VERSION
    NODE_VERSION    = NODE_VERSION
    SPINEL_COMMIT   = SPINEL_COMMIT
    RAILS_VERSION   = RAILS_VERSION
    SEQUEL_VERSION  = SEQUEL_VERSION
    MONGODB_VERSION = MONGODB_VERSION
  }
}

target "_variant" {
  context    = "."
  dockerfile = "images/variant/Dockerfile"
  contexts   = { base = "target:base" }
  args = {
    GO_VERSION      = GO_VERSION
    PYTHON_VERSION  = PYTHON_VERSION
    OTP_VERSION     = OTP_VERSION
    ELIXIR_VERSION  = ELIXIR_VERSION
    CRYSTAL_VERSION = CRYSTAL_VERSION
    JAVA_VERSION    = JAVA_VERSION
    GRADLE_VERSION  = GRADLE_VERSION
    JRUBY_VERSION   = JRUBY_VERSION
    DOTNET_VERSION  = DOTNET_VERSION
    SWIFT_VERSION   = SWIFT_VERSION
  }
}

target "go" {
  inherits = ["_variant"]
  tags     = tags("go")
  args     = { VARIANTS = "go" }
}
target "python" {
  inherits = ["_variant"]
  tags     = tags("python")
  args     = { VARIANTS = "python" }
}
target "elixir" {
  inherits = ["_variant"]
  tags     = tags("elixir")
  args     = { VARIANTS = "elixir" }
}
target "crystal" {
  inherits = ["_variant"]
  tags     = tags("crystal")
  args     = { VARIANTS = "crystal" }
}
target "jvm" {
  inherits = ["_variant"]
  tags     = tags("jvm")
  args     = { VARIANTS = "jvm" }
}
target "dotnet" {
  inherits = ["_variant"]
  tags     = tags("dotnet")
  args     = { VARIANTS = "dotnet" }
}
target "swift" {
  inherits = ["_variant"]
  tags     = tags("swift")
  args     = { VARIANTS = "swift" }
}
target "all" {
  inherits = ["_variant"]
  tags     = tags("all")
  args     = { VARIANTS = "go python elixir crystal jvm dotnet swift" }
}
