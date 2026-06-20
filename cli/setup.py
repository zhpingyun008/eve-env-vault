from setuptools import setup, find_packages

setup(
    name="env-vault",
    version="0.1.0",
    description="Team environment variable manager with AES-256-GCM encryption",
    author="Env Vault",
    author_email="team@env-vault.dev",
    packages=find_packages(),
    include_package_data=True,
    install_requires=[
        "click>=8.0",
        "cryptography>=41.0",
    ],
    entry_points={
        "console_scripts": [
            "env-vault=env_vault.cli:main",
        ],
    },
    python_requires=">=3.10",
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Topic :: Security :: Cryptography",
    ],
)
