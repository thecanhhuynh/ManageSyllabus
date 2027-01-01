from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("syllabuses", "0028_remove_templatesyllabus_file_and_file_clean"),
    ]

    operations = [
        migrations.AlterField(
            model_name="notification",
            name="message",
            field=models.TextField(),
        ),
    ]
