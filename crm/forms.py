from django import forms
from .models import Customer, Lead, Task

class StyledForm(forms.ModelForm):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-select' if isinstance(field.widget, forms.Select) else 'form-control'
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs['rows'] = 3

class CustomerForm(StyledForm):
    class Meta:
        model=Customer
        fields=['name','company','email','phone','city','notes']

class LeadForm(StyledForm):
    class Meta:
        model=Lead
        fields=['title','customer','source','status','value','notes']
        labels={'value':'Estimated deal value (INR)'}

class TaskForm(StyledForm):
    class Meta:
        model=Task
        fields=['title','lead','due_date','priority','status','notes']
        widgets={'due_date':forms.DateInput(format='%Y-%m-%d',attrs={'type':'date'})}
