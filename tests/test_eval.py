import pytest
from tests.eval import run_evaluation

def test_precision_threshold():
    #evaluation benchmarkını calıstırıp top-1 precision oranın belrilenen esigin (threshold)
    # altına düsmediğini dogrulamak icin (80)

    precision, _ = run_evaluation()
    assert precision >= 0.8, f"Precision score {precision:.2f}% is below the required 80.0% threshold"