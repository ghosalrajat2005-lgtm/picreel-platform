from django import forms
from .models import Offer

class OfferForm(forms.ModelForm):
    note = forms.CharField(
        required=False, 
        widget=forms.Textarea(attrs={'rows': 2, 'placeholder': 'Optional note along with your offer...'})
    )

    class Meta:
        model = Offer
        fields = ['amount', 'note']
        widgets = {
            'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
        }
