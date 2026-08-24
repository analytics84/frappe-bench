from setuptools import setup, find_packages

with open("requirements.txt") as f:
    install_requires = f.read().strip().split("\n")

setup(
    name="meridian_academies",
    version="0.0.1",
    description="CRM for Academies — built on Frappe CRM",
    author="Optiblack",
    author_email="analytics@optiblack.com",
    packages=find_packages(),
    zip_safe=False,
    include_package_data=True,
    install_requires=install_requires
)
