from django import forms
from .models import Listing


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    widget = MultipleFileInput(attrs={'class': 'form-control', 'accept': 'image/*'})

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if not data:
            return []
        if not isinstance(data, (list, tuple)):
            data = [data]
        return [single_file_clean(item, initial) for item in data]

class ListingForm(forms.ModelForm):
    images = MultipleImageField(required=False)

    class Meta:
        model = Listing
        fields = ['title', 'description', 'price', 'images']
        labels = {
            'price': 'Asking Price',
            'images': 'Product Images',
        }
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter item title'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Describe your item...'}),
            'price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Enter amount', 'step': '0.01'})
        }
