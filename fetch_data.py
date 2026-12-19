"""下載 AdventureWorksDW 官方範例資料到 data/，並用 SHA-256 確認檔案和本專案建立時用的完全相同。

來源：microsoft/sql-server-samples（MIT 授權，見 data/LICENSE-sql-server-samples）
samples/databases/adventure-works/data-warehouse-install-script/
只下載這個專案用到的 16 張表和建表 SQL（欄名從 SQL 取）。
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

BASE = ("https://raw.githubusercontent.com/microsoft/sql-server-samples/master/"
        "samples/databases/adventure-works/data-warehouse-install-script/")
DATA = Path(__file__).resolve().parent / "data"
FILES = {
    "DimAccount.csv": "4d056c310c97a247cd0c11c8ba6d8f393c0c385b167b76c5ceeb94345058bf9e",
    "DimCurrency.csv": "9ff911e2d0447204806722e736d74e9686faad7c68b9fe896446ed83264239f6",
    "DimDate.csv": "1be7b27194b4b5dae6fb3d619d81c34c0757a748be6381e5d765c42c5db132f8",
    "DimDepartmentGroup.csv": "4802f96fbb3aec748d1e86d87d02844aaefa4f9c9e757eb5e1c987ccd1dbd03d",
    "DimEmployee.csv": "35da8bbbba32e12f878c138178921d16f71dec9381221cf9e4b535d106a21859",
    "DimOrganization.csv": "e6a48bf30b9799dcf89d21beefd6a203fd77074e491de14102d5c53981a60636",
    "DimProduct.csv": "8e06a201098caef67bf6e38a93042738329d9fba5dac0f3dedb3dffbdac5c4f5",
    "DimProductCategory.csv": "1caaa9b3d7fcc7f238b1216115a502caaad5b9ca9ca035df098db515393c069d",
    "DimProductSubcategory.csv": "4496a2e75fc0279f80acb8b68a8a4e68f88b24271973f4a457e30e1a96cc1f90",
    "DimSalesTerritory.csv": "24945e074b1eb4d76a3c4e8eb750f12e13eccd20f504ed52951c85dd8e3c1c64",
    "DimScenario.csv": "d8ce7211d3a57e7c8ae76d0b10ae1c93c2330de10030dd249651c26b034da5eb",
    "FactCurrencyRate.csv": "20481966a4b00da5a88a4c6c5928a571d556e50775ff3c0800b1ac8833231ef4",
    "FactFinance.csv": "3b8bd6cef3a61b880ff45a47480e8dd9a1d3a4c12db1d35934f0f739c0e63624",
    "FactInternetSales.csv": "0f87171a41f56a40d7f5f6261286e3dde83c88178fff5d55a36636e6150ed3be",
    "FactResellerSales.csv": "d682b163017d95a7c3a7e026ecfd909a09f21b4c43750a844a5ce3dea4d1e274",
    "FactSalesQuota.csv": "33e2a1c5ef5ed3ced8fbcb7ef1f5a4206f083065c48ada7fdc19e3272e7274a9",
    "instawdbdw.sql": "908ed29f7412234a65c781b0573b8fe6161d164c5d873b197467a2317aae9172",
}


def main():
    DATA.mkdir(exist_ok=True)
    bad = []
    for name, sha in FILES.items():
        path = DATA / name
        if not path.exists():
            print(f"下載 {name}")
            urllib.request.urlretrieve(BASE + name, path)
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != sha:
            bad.append(name)
    if bad:
        sys.exit(f"這些檔案和專案建立時的版本不同（官方可能更新過）：{', '.join(bad)}")
    print(f"{len(FILES)} 個檔案都在 data/，內容和專案建立時相同")


if __name__ == "__main__":
    main()
