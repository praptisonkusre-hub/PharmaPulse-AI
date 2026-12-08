
-- =============================================
-- PharmaPulse AI
-- SQL Server Database Setup
-- =============================================

-- Create database if it does not exist
IF DB_ID('PharmaPulse_AI') IS NULL
BEGIN
    CREATE DATABASE PharmaPulse_AI;
END
GO

USE PharmaPulse_AI;
GO

-- 1. Medicines Table
IF OBJECT_ID('dbo.medicines', 'U') IS NULL
BEGIN
    CREATE TABLE medicines (
        medicine_id VARCHAR(10) PRIMARY KEY,
        medicine_name VARCHAR(100) NOT NULL,
        category VARCHAR(50),
        manufacturer VARCHAR(100),
        unit_price DECIMAL(10,2) NOT NULL,
        reorder_level INT NOT NULL,
        created_at DATETIME DEFAULT GETDATE()
    );
END
GO

-- 2. Suppliers Table
IF OBJECT_ID('dbo.suppliers', 'U') IS NULL
BEGIN
    CREATE TABLE suppliers (
        supplier_id INT IDENTITY(1,1) PRIMARY KEY,
        supplier_name VARCHAR(100) NOT NULL,
        contact_number VARCHAR(20),
        email VARCHAR(100),
        address VARCHAR(255)
    );
END
GO

-- 3. Medicine Batches Table
IF OBJECT_ID('dbo.medicine_batches', 'U') IS NULL
BEGIN
    CREATE TABLE medicine_batches (
        batch_id INT IDENTITY(1,1) PRIMARY KEY,
        medicine_id VARCHAR(10) NOT NULL,
        batch_number VARCHAR(50) NOT NULL,
        quantity INT NOT NULL,
        expiry_date DATE NOT NULL,
        purchase_price DECIMAL(10,2) NOT NULL,
        selling_price DECIMAL(10,2) NOT NULL,

        CONSTRAINT FK_Batches_Medicines
        FOREIGN KEY (medicine_id)
        REFERENCES medicines(medicine_id),

        CONSTRAINT UQ_Medicine_Batch
        UNIQUE (medicine_id, batch_number)
    );
END
GO

-- 4. Sales Table
IF OBJECT_ID('dbo.sales', 'U') IS NULL
BEGIN
    CREATE TABLE sales (
        sale_id INT IDENTITY(1,1) PRIMARY KEY,
        sale_date DATETIME DEFAULT GETDATE(),
        total_amount DECIMAL(12,2) NOT NULL
    );
END
GO

-- 5. Sale Items Table
IF OBJECT_ID('dbo.sale_items', 'U') IS NULL
BEGIN
    CREATE TABLE sale_items (
        sale_item_id INT IDENTITY(1,1) PRIMARY KEY,
        sale_id INT NOT NULL,
        batch_id INT NOT NULL,
        quantity_sold INT NOT NULL,
        unit_price DECIMAL(10,2) NOT NULL,

        CONSTRAINT FK_SaleItems_Sales
        FOREIGN KEY (sale_id)
        REFERENCES sales(sale_id),

        CONSTRAINT FK_SaleItems_Batches
        FOREIGN KEY (batch_id)
        REFERENCES medicine_batches(batch_id),

        CONSTRAINT CK_Quantity_Sold
        CHECK (quantity_sold > 0)
    );
END
GO

-- 6. Purchases Table
IF OBJECT_ID('dbo.purchases', 'U') IS NULL
BEGIN
    CREATE TABLE purchases (
        purchase_id INT IDENTITY(1,1) PRIMARY KEY,
        supplier_id INT NOT NULL,
        purchase_date DATETIME DEFAULT GETDATE(),
        total_amount DECIMAL(12,2) NOT NULL,

        CONSTRAINT FK_Purchases_Suppliers
        FOREIGN KEY (supplier_id)
        REFERENCES suppliers(supplier_id)
    );
END
GO

-- 7. Purchase Items Table
IF OBJECT_ID('dbo.purchase_items', 'U') IS NULL
BEGIN
    CREATE TABLE purchase_items (
        purchase_item_id INT IDENTITY(1,1) PRIMARY KEY,
        purchase_id INT NOT NULL,
        batch_id INT NOT NULL,
        quantity_purchased INT NOT NULL,
        purchase_price DECIMAL(10,2) NOT NULL,

        CONSTRAINT FK_PurchaseItems_Purchases
        FOREIGN KEY (purchase_id)
        REFERENCES purchases(purchase_id),

        CONSTRAINT FK_PurchaseItems_Batches
        FOREIGN KEY (batch_id)
        REFERENCES medicine_batches(batch_id),

        CONSTRAINT CK_Quantity_Purchased
        CHECK (quantity_purchased > 0)
    );
END
GO

-- Verify all seven tables
SELECT TABLE_NAME
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_TYPE = 'BASE TABLE'
ORDER BY TABLE_NAME;
GO

PRINT 'PharmaPulse AI database setup completed successfully!';
GO
