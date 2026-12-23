import launch
from scripts.physton_prompt.get_lang import get_lang

packages = {
    "fastapi": "fastapi",
    "execjs": "PyExecJS",
    "lxml": "lxml",
    "tqdm": "tqdm",
    "pathos": "pathos",
    "cryptography": "cryptography",
    # OpenAI remains for the separate prompt-generation feature.
    "requests": "requests",
    "openai": "openai",
}


def get_packages_state():
    states = []
    for package_name in packages:
        package = packages[package_name]
        item = {"name": package_name, "package": package, "state": False}
        if launch.is_installed(package) or launch.is_installed(package_name):
            item["state"] = True

        states.append(item)

    return states


def install_package(name, package):
    result = {"state": False, "message": ""}
    try:
        launch.run_pip(f"install {package}", f"sd-webui-prompt-all-in-one: {name}")
        result["state"] = True
        result["message"] = get_lang("install_success", {"0": package})
    except Exception as e:
        print(e)
        print(f"Warning: Failed to install {package}, some preprocessors may not work.")
        result["message"] = get_lang("install_failed", {"0": package}) + "\n" + str(e)
    return result

