class MaintainerDefenseKit < Formula
  desc "Audit repository governance and GitHub Actions risk offline"
  homepage "https://github.com/thangldw/maintainer-desk"
  url "https://github.com/thangldw/maintainer-desk/releases/download/v1.4.2/maintainer-defense-kit.py"
  sha256 "768cf42ed55e8947632bf911f7ecb78993dd64a8a4cde78f943082f06c9fe8a7"
  license "Apache-2.0"

  depends_on "python@3.12"

  def install
    libexec.install "maintainer-defense-kit.py" => "maintainer-defense"
    chmod 0755, libexec/"maintainer-defense"
    bin.write_exec_script libexec/"maintainer-defense"
  end

  test do
    assert_match "auditor 1.4.2; kit 1.4.2", shell_output("#{bin}/maintainer-defense --version")
    assert_match "findings", shell_output("#{bin}/maintainer-defense audit #{testpath} --format summary")
  end
end
