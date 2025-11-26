import sqlite3
import pandas as pd
import logging
from Ingestion_db import ingest_db

logging.basicConfig(
    filename="logs/get_vendor_summary.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    filemode='a'
)

def create_vendor_summary(conn):
    '''This function will merge columns from multiple tables and perform feature engineering in order to create one dataframe which 
    has all the stuff that we need'''
    vendor_sales_summary = pd.read_sql_query("""
        WITH FreightSummary AS (
            SELECT
                VendorNumber,
                SUM(Freight) AS FreightCost
            FROM Vendor_invoice
            GROUP BY VendorNumber
        ),

        PurchaseSummary AS (
            SELECT
                p.VendorNumber,
                p.VendorName,
                p.Brand,
                p.Description,
                p.PurchasePrice,
                pp.Price as ActualPrice,
                pp.Volume,
                SUM(p.quantity) AS TotalPurchaseQuantity,
                SUM(p.dollars) AS TotalPurchaseDollars
            FROM purchases p
            JOIN purchase_prices pp 
                ON p.brand = pp.brand
            WHERE p.PurchasePrice > 0
            GROUP BY
                p.VendorNumber,
                p.VendorName,
                p.Brand,
                p.Description,
                p.PurchasePrice,
                pp.price,
                pp.volume
        ),

        SalesSummary AS (
            SELECT
                vendorno,
                brand,
                SUM(SalesQuantity) AS TotalSalesQuantity,
                SUM(SalesDollars) AS TotalSalesDollars,
                SUM(SalesPrice) AS TotalSalesPrice,
                SUM(ExciseTax) AS TotalExciseTax
            FROM sales
            GROUP BY VendorNo, Brand
        )

        SELECT
            ps.VendorNumber,
            ps.VendorName,
            ps.Brand,
            ps.Description,
            ps.PurchasePrice,
            ps.ActualPrice,
            ps.Volume,
            ps.TotalPurchaseQuantity,
            ps.TotalPurchaseDollars,
            ss.TotalSalesQuantity,
            ss.TotalSalesDollars,
            ss.TotalSalesPrice,
            ss.TotalExciseTax,
            fs.FreightCost
        FROM purchasesummary ps
        LEFT JOIN salessummary ss
            ON ps.vendornumber = ss.vendorno
            AND ps.brand = ss.brand
        LEFT JOIN freightsummary fs
            ON ps.vendornumber = fs.vendornumber
        ORDER BY 9 DESC
    """, conn)
    
    return vendor_sales_summary

def clean_data(df):
    # Cleaning and Preprocessing
    df['Volume'] = df['Volume'].astype('float64')
    df.fillna(0, inplace=True)
    df['VendorName'] = df['VendorName'].str.strip()

    # Feature Engineering
    df['GrossProfit'] = df['TotalSalesDollars'] - df['TotalPurchaseDollars']
    df['ProfitMargin'] = (df['GrossProfit'] / df['TotalSalesDollars']) * 100
    df['StockTurnover'] = df['TotalSalesQuantity'] / df['TotalPurchaseQuantity']
    df['SalesPurchaseRatio'] = df['TotalSalesDollars'] / df['TotalPurchaseDollars']

    return df

if __name__ == '__main__':
    conn = sqlite3.connect('inventory.db')
    
    logging.info('Creating vendor summary table...')
    summary_df = create_vendor_summary(conn)
    logging.info(summary_df.head())
    
    logging.info('Ingesting Data...')
    clean_df = clean_data(summary_df)  # Ensure you clean the summary_df here
    ingest_db(clean_df, 'vendor_sales_summary', conn)
    logging.info('Complete')
