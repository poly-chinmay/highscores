import pytest
from app.services.adaptive import AdaptiveEngine

@pytest.fixture
def engine():
    return AdaptiveEngine()

def test_theta_increases_on_correct_answer(engine):
    initial_theta = 0.5
    difficulty = 0.5
    
    new_theta = engine.update_theta(initial_theta, difficulty, is_correct=True)
    
    assert new_theta > initial_theta

def test_theta_decreases_on_incorrect_answer(engine):
    initial_theta = 0.5
    difficulty = 0.5
    
    new_theta = engine.update_theta(initial_theta, difficulty, is_correct=False)
    
    assert new_theta < initial_theta

def test_theta_remains_bounded_upper(engine):
    # Pass a starting theta near 1.0 and answer a very hard question correctly
    initial_theta = 0.95
    difficulty = 0.95
    
    # Force multiple massive jumps
    new_theta = engine.update_theta(initial_theta, difficulty, is_correct=True)
    new_theta = engine.update_theta(new_theta, difficulty, is_correct=True)
    
    assert new_theta <= 1.0

def test_theta_remains_bounded_lower(engine):
    # Pass a starting theta near 0.0 and answer an easy question incorrectly
    initial_theta = 0.05
    difficulty = 0.10
    
    # Force multiple massive drops
    new_theta = engine.update_theta(initial_theta, difficulty, is_correct=False)
    new_theta = engine.update_theta(new_theta, difficulty, is_correct=False)
    
    assert new_theta >= 0.0

def test_hard_question_correct_yields_larger_gain(engine):
    initial_theta = 0.5
    
    # Answer an easy question correctly
    easy_difficulty = 0.2
    easy_theta = engine.update_theta(initial_theta, easy_difficulty, is_correct=True)
    gain_from_easy = easy_theta - initial_theta
    
    # Answer a hard question correctly
    hard_difficulty = 0.8
    hard_theta = engine.update_theta(initial_theta, hard_difficulty, is_correct=True)
    gain_from_hard = hard_theta - initial_theta
    
    assert gain_from_hard > gain_from_easy

def test_numerical_stability_repeated_updates(engine):
    theta = 0.5
    difficulty = 0.5
    
    # Alternate correct and incorrect on exact same difficulty
    for _ in range(50):
        theta = engine.update_theta(theta, difficulty, is_correct=True)
        theta = engine.update_theta(theta, difficulty, is_correct=False)
        
    # The alternating pattern around 0.5 should keep theta clustered near the center without NaN explosions
    assert 0.4 < theta < 0.6
