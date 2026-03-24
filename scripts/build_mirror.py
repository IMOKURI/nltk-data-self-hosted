import hashlib
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
import xml.etree.ElementTree as ET


INDEX_URL = os.environ.get(
    "NLTK_INDEX_URL",
    "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/index.xml",
)
DATA_ROOT = Path(os.environ.get("NLTK_DATA_ROOT", "/srv/nltk-data")).resolve()
PACKAGE_SPEC = os.environ.get("NLTK_PACKAGES", "popular")


def fetch_bytes(url: str) -> bytes:
    try:
        with urlopen(url) as response:
            return response.read()
    except (HTTPError, URLError) as exc:
        raise SystemExit(f"failed to fetch {url}: {exc}") from exc


def parse_index() -> ET.Element:
    return ET.fromstring(fetch_bytes(INDEX_URL))


def split_package_spec(spec: str) -> list[str]:
    parts = [item.strip() for item in spec.split(",")]
    return [item for item in parts if item]


def build_maps(root: ET.Element) -> tuple[dict[str, ET.Element], dict[str, ET.Element]]:
    packages = {
        package.attrib["id"]: package
        for package in root.findall("./packages/package")
    }
    collections = {
        collection.attrib["id"]: collection
        for collection in root.findall("./collections/collection")
    }
    return packages, collections


def resolve_package_ids(
    tokens: list[str],
    packages: dict[str, ET.Element],
    collections: dict[str, ET.Element],
) -> tuple[set[str], set[str]]:
    resolved_packages: set[str] = set()
    resolved_collections: set[str] = set()
    pending = list(tokens)

    while pending:
        token = pending.pop()
        if token in packages:
            resolved_packages.add(token)
            continue
        if token in collections:
            if token in resolved_collections:
                continue
            resolved_collections.add(token)
            for item in collections[token].findall("./item"):
                ref = item.attrib["ref"]
                if ref in packages:
                    resolved_packages.add(ref)
                elif ref in collections:
                    pending.append(ref)
                else:
                    raise SystemExit(f"collection '{token}' references unknown item '{ref}'")
            continue
        raise SystemExit(f"unknown package or collection '{token}'")

    return resolved_packages, resolved_collections


def verify_sha256(package_id: str, expected: str, content: bytes) -> None:
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected:
        raise SystemExit(
            f"sha256 mismatch for {package_id}: expected {expected}, got {actual}"
        )


def download_packages(package_ids: set[str], packages: dict[str, ET.Element]) -> None:
    for package_id in sorted(package_ids):
        package = packages[package_id]
        subdir = package.attrib["subdir"]
        url = package.attrib["url"]
        destination = DATA_ROOT / "packages" / subdir / f"{package_id}.zip"
        destination.parent.mkdir(parents=True, exist_ok=True)

        print(f"downloading {package_id} -> {destination}")
        content = fetch_bytes(url)
        expected_sha256 = package.attrib.get("sha256_checksum")
        if expected_sha256:
            verify_sha256(package_id, expected_sha256, content)
        destination.write_bytes(content)


def write_filtered_index(
    package_ids: set[str],
    collection_ids: set[str],
    packages: dict[str, ET.Element],
    collections: dict[str, ET.Element],
) -> None:
    root = ET.Element("nltk_data")
    packages_node = ET.SubElement(root, "packages")
    collections_node = ET.SubElement(root, "collections")

    for package_id in sorted(package_ids):
        packages_node.append(ET.fromstring(ET.tostring(packages[package_id], encoding="unicode")))

    for collection_id in sorted(collection_ids):
        original = collections[collection_id]
        cloned = ET.fromstring(ET.tostring(original, encoding="unicode"))
        for item in list(cloned.findall("./item")):
            if item.attrib["ref"] not in package_ids and item.attrib["ref"] not in collection_ids:
                cloned.remove(item)
        collections_node.append(cloned)

    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(DATA_ROOT / "index.xml", encoding="utf-8", xml_declaration=True)


def main() -> None:
    tokens = split_package_spec(PACKAGE_SPEC)
    if not tokens:
        raise SystemExit("NLTK_PACKAGES must not be empty")

    root = parse_index()
    packages, collections = build_maps(root)
    package_ids, collection_ids = resolve_package_ids(tokens, packages, collections)
    download_packages(package_ids, packages)
    write_filtered_index(package_ids, collection_ids, packages, collections)
    print(f"mirrored {len(package_ids)} packages for selectors: {', '.join(tokens)}")


if __name__ == "__main__":
    main()
