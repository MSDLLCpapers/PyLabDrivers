from setuptools import setup, find_packages

setup(
    name='pylabdrivers',
    version='0.2.0',
    description='Python drivers for remote controlling chemistry lab instruments.',
    author='Fazel Bateni',
    author_email='fazel.bateni@msd.com',
    url='https://github.com/MSDLLCpapers/PyLabDrivers',
    packages=find_packages(),
    include_package_data=True,
    package_data={
        '': ['config/*.yaml'],
    },
    install_requires=[
        'pyserial',
        'nidaqmx',
        'pyModbusTCP',
        'pyvisa',
        'pyvisa-py',
        'six',
        'pyyaml',
        'keller-protocol',
        'ftdi-serial>=0.1.0',
    ],
    extras_require={
        'dev': [
            'pytest',
        ],
    },
    classifiers=[
        'Development Status :: 4 - Beta',
        'Intended Audience :: Science/Research',
        'License :: OSI Approved :: MIT License',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.8',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Topic :: Scientific/Engineering :: Chemistry',
    ],
    python_requires='>=3.8',
)
