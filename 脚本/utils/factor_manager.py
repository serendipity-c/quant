import pandas as pd

class FactorManager:

    @staticmethod
    def load(
        factor_name
    ):

        return pd.read_csv(
            f"factor_library/{factor_name}.csv"
        )

