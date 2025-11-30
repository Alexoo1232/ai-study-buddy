from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='uploaddocument',
            name='extracted_text',
            field=models.TextField(blank=True, default=''),
        ),
        migrations.AddField(
            model_name='uploaddocument',
            name='flashcards',
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name='uploaddocument',
            name='summary',
            field=models.TextField(blank=True, default=''),
        ),
    ]
