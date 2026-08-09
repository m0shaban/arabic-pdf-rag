from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="arabic-pdf-rag",
    version="0.1.0",
    description="Arabic-First PDF Extraction, RTL Normalization & Table Chunking Engine for RAG Systems",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="Mohamed Shaban (محمد شعبان العتماني)",
    author_email="msalatmani@gmail.com",
    url="https://nesronix.org",
    project_urls={
        "Homepage": "https://nesronix.org",
        "Source": "https://github.com/Nesronix/arabic-pdf-rag",
        "Personal Source": "https://github.com/m0shaban/arabic-pdf-rag",
        "Company": "https://robovai.tech",
        "Author Portfolio": "https://msalatmani.org",
    },
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    package_data={"": ["py.typed"]},
    include_package_data=True,
    python_requires=">=3.8",
    install_requires=[
        "pypdf>=3.9.0", "arabic-reshaper>=3.0.0", "python-bidi>=0.4.2"
    ],
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
    ],
)
