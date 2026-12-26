class MaintainerDefenseKit < Formula
  desc "Audit repository governance and GitHub Actions risk offline"
  homepage "https://github.com/thangldw/maintainer-desk"
  url "https://github.com/thangldw/maintainer-desk/releases/download/v1.4.3/maintainer-defense-kit.py"
  sha256 "5997a3f49127d1bffe3eb9224331dbf921656bc73bd1c73e3e6ef961a3957573"
  license "Apache-2.0"

  depends_on "python@3.12"

  def install
    libexec.install "maintainer-defense-kit.py" => "maintainer-defense"
    chmod 0755, libexec/"maintainer-defense"
    bin.write_exec_script libexec/"maintainer-defense"
  end

  test do
    assert_match "auditor 1.4.3; kit 1.4.3", shell_output("#{bin}/maintainer-defense --version")
    assert_match "findings", shell_output("#{bin}/maintainer-defense audit #{testpath} --format summary")
  end
end
