from mercato.app import create_app


def test_shipping_options_are_available_for_ireland():
    app = create_app()

    options = app.shipping.options("IE", 1000)

    assert options
