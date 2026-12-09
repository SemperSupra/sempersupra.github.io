"""Synthetic-only Guacamole mapping policy oracle (not production authorization).

The container's test-only static mapping MUST deny copy/paste and user input.
Never print or export the generated synthetic password.
"""
import argparse
import pathlib
import tempfile
import xml.etree.ElementTree as ET

REQUIRED = {
    "hostname": "r17-vnc",
    "port": "5900",
    "disable-copy": "true",
    "disable-paste": "true",
    "read-only": "true",
    "enable-sftp": "false",
}

def check(path):
    root = ET.parse(path).getroot()
    assert root.tag == "user-mapping"
    users = root.findall("authorize")
    assert len(users) == 1, "Exactly one synthetic principal required"
    user = users[0]
    assert user.attrib.get("username") == "synthetic-r17"
    assert user.attrib.get("password"), "Synthetic password missing"
    connection = user.findall("connection")
    assert len(connection) == 1 and connection[0].attrib.get("name") == "Synthetic RFB"
    node = connection[0]
    assert node.findtext("protocol") == "vnc"
    params = node.findall("param")
    values = {}
    for p in params:
        name = p.attrib.get("name")
        assert name not in values, "Duplicate mapping parameter"
        values[name] = (p.text or "").strip()
    assert values == REQUIRED, "Unexpected/missing Guacamole connection parameter"
    assert "disable-clipboard" not in values, "Unsupported umbrella clipboard parameter"
    return True

def fixture(params=REQUIRED):
    tags = "".join(f'<param name="{name}">{val}</param>' for name, val in params.items())
    return ('<user-mapping><authorize username="synthetic-r17" password="test-only">'
            '<connection name="Synthetic RFB"><protocol>vnc</protocol>'
            + tags + '</connection></authorize></user-mapping>')

def selftest():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "mapping.xml"
        path.write_text(fixture())
        assert check(path)
        # Negative proofs: VNC-originated clipboard, browser paste, input,
        # file transfer, and destination cannot silently acquire defaults.
        for key in ("disable-copy", "disable-paste", "read-only", "enable-sftp", "hostname"):
            damaged = dict(REQUIRED)
            del damaged[key]
            path.write_text(fixture(damaged))
            try:
                check(path)
            except AssertionError:
                pass
            else:
                raise AssertionError("Removal of parameter admitted: " + key)
        damaged = dict(REQUIRED)
        damaged["hostname"] = "another-host"
        path.write_text(fixture(damaged))
        try:
            check(path)
        except AssertionError:
            pass
        else:
            raise AssertionError("Unauthorized target hostname accepted")
    print("GUAC_R19_POLICY_SELFTEST PASS", flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mapping", nargs="?")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        selftest()
    else:
        if not args.mapping:
            parser.error("Provide a generated synthetic mapping path")
        assert check(args.mapping)
        print("GUAC_R19_SYNTHETIC_MAPPING_POLICY PASS", flush=True)
