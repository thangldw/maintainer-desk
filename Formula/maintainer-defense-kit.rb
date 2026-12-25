class MaintainerDefenseKit < Formula
  desc "Audit repository governance and GitHub Actions risk offline"
  homepage "https://github.com/thangldw/maintainer-desk"
  url "https://github.com/thangldw/maintainer-desk/releases/download/v1.4.1/maintainer-defense-kit.py"
  sha256 "3a4db39fa8acfdc6f6e7d1c9c756113376e004ba446479c6d87ffe1e2717598d"
  license "Apache-2.0"

  depends_on "python@3.12"

  def install
    libexec.install "maintainer-defense-kit.py" => "maintainer-defense"
    chmod 0755, libexec/"maintainer-defense"
    bin.write_exec_script libexec/"maintainer-defense"
  end

  test do
    assert_match "auditor 1.4.1; kit 1.4.1", shell_output("#{bin}/maintainer-defense --version")
    assert_match "findings", shell_output("#{bin}/maintainer-defense audit #{testpath} --format summary")
  end
end
