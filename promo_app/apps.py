from django.apps import AppConfig

class PromoAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'promo_app'
    verbose_name = 'SMS Promo Bot'

if __name__ == "__main__":
    app.run(debug=True, port=5000)