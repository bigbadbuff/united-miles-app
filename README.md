# United Deal Evaluator

A Streamlit app that answers "is this United offer worth it?" for:

- **Award Accelerator** (extra miles, optionally with PQP, offered at checkout)
- **Tickets**: cash vs award vs Money + Miles
- **Break-even**: most miles worth spending for a cash fare, or the cash fare to beat for a miles price
- **Upgrades**: cash upgrade vs miles + co-pay vs buying the higher cabin
- **Buying miles**

## How it decides

Every option becomes one **net cost**:

```
cash paid + miles spent × your mile value − miles earned × your mile value − PQP earned × PQP value
```

"Miles earned" includes the **United Club card** (5x on United purchases by default, plus 1 PQP per $15),
flight miles on cash fares by Premier status, and 1 PQP per 100 miles on United-operated awards.
PQP are worth $0 unless you set a value per PQP or a status goal: in goal mode they're worth what
you say the tier is worth, but only if they push you over the threshold.

The old Award Accelerator check divided the price by the PQP and called anything under $1.30 per PQP
"excellent", so $1,000 for 1,000 miles + 1,000 PQP came out as a great deal. It now compares the value you
get with the price you pay, and tells you the PQP value and mile value at which the offer breaks even.

The maths is in `calc.py` (no Streamlit), tested by `test_calc.py`.

## Run it

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Tests: `pip install pytest && pytest -q test_calc.py`

Docker: `docker build -t united-miles . && docker run -p 8501:8501 united-miles`

`streamlit_app_with_base_fare.py`, `streamlit_claude_app.py`, `enhanced_app.py` and `ios/` are older
experiments from the original fork and aren't used.
