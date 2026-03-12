"""
==============================================================
Module : analytics/ml_ranker.py
Purpose: Train ML model using historical price data and
         classify products into price tiers.
==============================================================
"""

import sqlite3
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix


class ProductRanker:

    def __init__(self, db_path="data/price_tracker.db"):

        self.db_path = db_path
        self.model = DecisionTreeClassifier(random_state=42)
        self.trained = False

    # --------------------------------------------------
    # Load dataset from SQLite database
    # --------------------------------------------------

    def load_dataset(self):

        conn = sqlite3.connect(self.db_path)

        query = """
        SELECT price, price_category
        FROM price_records
        WHERE price IS NOT NULL
        """

        df = pd.read_sql(query, conn)

        conn.close()

        if df.empty:
            raise ValueError("Database contains no training data")

        # Remove rows where category is missing
        df = df.dropna(subset=["price_category"])

        # Convert price
        df["price"] = df["price"].astype(float)

        # Convert category to numeric labels
        tier_map = {
            "Budget": 1,
            "Mid Range": 2,
            "Premium": 3
        }

        df["tier"] = df["price_category"].map(tier_map)

        # Drop rows where mapping failed
        df = df.dropna()

        return df

    # --------------------------------------------------
    # Train model and print evaluation metrics
    # --------------------------------------------------

    def train_model(self):

        df = self.load_dataset()

        X = df[["price"]]
        y = df["tier"]

        X_train, X_test, y_train, y_test = train_test_split(
            X, y,
            test_size=0.2,
            random_state=42
        )

        self.model.fit(X_train, y_train)

        predictions = self.model.predict(X_test)

        accuracy = accuracy_score(y_test, predictions)
        precision = precision_score(y_test, predictions, average="weighted", zero_division=0)
        recall = recall_score(y_test, predictions, average="weighted", zero_division=0)
        f1 = f1_score(y_test, predictions, average="weighted", zero_division=0)

        print("\n================ ML MODEL EVALUATION ================")
        print(f"Training Samples : {len(X_train)}")
        print(f"Testing Samples  : {len(X_test)}")
        print(f"Accuracy         : {accuracy:.3f}")
        print(f"Precision        : {precision:.3f}")
        print(f"Recall           : {recall:.3f}")
        print(f"F1 Score         : {f1:.3f}")
        print("\nConfusion Matrix:")
        print(confusion_matrix(y_test, predictions))
        print("=====================================================\n")

        self.trained = True

    # --------------------------------------------------
    # Predict tier for new product
    # --------------------------------------------------

    def predict_tier(self, product):

        if not self.trained:
            raise RuntimeError("Model not trained")

        df = pd.DataFrame([{
            "price": float(product.get("price", 0))
        }])

        tier = self.model.predict(df)[0]

        labels = {
            1: "Budget",
            2: "Mid Range",
            3: "Premium"
        }

        return labels[tier]