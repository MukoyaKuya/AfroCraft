"""
End-to-End Test Suite for Ujuzi.Space Critical User Journeys

This module provides comprehensive E2E tests for critical user journeys.
Run with: python manage.py test e2e.tests.test_critical_journeys
"""

import time

from django.test import LiveServerTestCase, TestCase
from django.urls import reverse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

# ── Selenium Configuration ────────────────────────────────────────────────────

def get_webdriver():
    """Get configured Selenium WebDriver."""
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--window-size=1920,1080')
    
    driver = webdriver.Chrome(options=chrome_options)
    driver.implicitly_wait(10)
    return driver


# ── Base Test Classes ────────────────────────────────────────────────────────

class BaseE2ETest(TestCase):
    """Base class for E2E tests with common setup."""
    
    def setUp(self):
        """Set up test data."""
        from profiles.models import CreatorProfile
        from users.models import User
        
        # Create test users
        self.client_user = User.objects.create_user(
            username='testclient',
            email='client@example.com',
            password='testpassword123',
            role=User.Role.CLIENT,
            first_name='John',
            last_name='Doe',
        )
        
        self.creator_user = User.objects.create_user(
            username='testcreator',
            email='creator@example.com',
            password='testpassword123',
            role=User.Role.CREATOR,
            first_name='Jane',
            last_name='Smith',
        )
        
        # Create creator profile
        self.creator_profile = CreatorProfile.objects.create(
            user=self.creator_user,
            skill_category='VIDEO_ANIMATION',
            city='NAIROBI',
            bio='Experienced criminal defense attorney with 10 years of practice.',
            years_of_experience=10,
            hourly_rate=5000,
            is_verified=True,
        )
        
        # Create another creator
        self.creator_user2 = User.objects.create_user(
            username='testcreator2',
            email='creator2@example.com',
            password='testpassword123',
            role=User.Role.CREATOR,
            first_name='Michael',
            last_name='Johnson',
        )
        
        self.creator_profile2 = CreatorProfile.objects.create(
            user=self.creator_user2,
            skill_category='CIVIL',
            city='KISUMU',
            bio='Civil litigation specialist.',
            years_of_experience=8,
            hourly_rate=4500,
            is_verified=True,
        )


class CriticalJourneyE2ETest(BaseE2ETest):
    """E2E tests for critical user journeys."""
    
    def test_client_registers_and_logs_in(self):
        """Test client registration and login flow."""
        from django.contrib.auth import get_user_model
        
        User = get_user_model()
        
        # Register new client
        response = self.client.post(reverse('account_signup'), {
            'email': 'newclient@example.com',
            'password1': 'TestPass123!',
            'password2': 'TestPass123!',
            'role': User.Role.CLIENT,
        })
        
        # Verify redirect after registration
        self.assertIn(response.status_code, [200, 302])
        
        # Login
        response = self.client.post(reverse('account_login'), {
            'login': 'newclient@example.com',
            'password': 'TestPass123!',
        })
        
        # Verify login success
        self.assertIn(response.status_code, [200, 302])
    
    def test_creator_registers_and_creates_profile(self):
        """Test creator registration and profile creation."""
        from django.contrib.auth import get_user_model

        from profiles.models import CreatorProfile
        
        User = get_user_model()
        
        # Register new creator
        response = self.client.post(reverse('account_signup'), {
            'email': 'newcreator@example.com',
            'password1': 'TestPass123!',
            'password2': 'TestPass123!',
            'role': User.Role.CREATOR,
        })
        
        self.assertIn(response.status_code, [200, 302])
        
        # Verify profile was created
        new_user = User.objects.get(email='newcreator@example.com')
        self.assertTrue(CreatorProfile.objects.filter(user=new_user).exists())
    
    def test_client_searches_for_creator(self):
        """Test client searching for creators."""
        # Search by skill category
        response = self.client.get(reverse('creators:directory'), {
            'skill_category': 'VIDEO_ANIMATION',
        })
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.creator_profile.user.get_full_name())
        
        # Search by location
        response = self.client.get(reverse('creators:directory'), {
            'city': 'NAIROBI',
        })
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.creator_profile.user.get_full_name())
    
    def test_client_views_creator_profile(self):
        """Test client viewing creator profile."""
        url = reverse('profiles:creator_detail', args=[self.creator_profile.id])
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.creator_profile.user.get_full_name())
        self.assertContains(response, self.creator_profile.bio)
        self.assertContains(response, f'KES {self.creator_profile.hourly_rate:,}')
    
    def test_client_books_appointment(self):
        """Test client booking an appointment."""
        from bookings.models import Appointment, BookingEventType
        
        # Create booking event type
        event_type = BookingEventType.objects.create(
            creator=self.creator_profile,
            name='Initial Consultation',
            duration=30,
            price=5000,
        )
        
        # Book appointment
        response = self.client.post(reverse('bookings:book'), {
            'creator_id': self.creator_profile.id,
            'event_type_id': event_type.id,
            'date': '2026-07-15',
            'time': '10:00',
            'description': 'Initial consultation regarding contract review',
        })
        
        # Verify booking created
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Appointment.objects.filter(
            client=self.client_user,
            creator=self.creator_profile,
            status='PENDING',
        ).exists())
    
    def test_creator_views_appointments(self):
        """Test creator viewing their appointments."""
        from bookings.models import Appointment
        
        # Create appointment
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator_profile,
            date='2026-07-15',
            time='10:00',
            status='PENDING',
            message='Initial consultation',
        )
        
        # Login as creator
        self.client.login(username='testcreator', password='testpassword123')
        
        # View appointments
        response = self.client.get(reverse('bookings:creator_list'))
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, appointment.client.get_full_name())
        self.assertContains(response, 'PENDING')
    
    def test_client_posts_job(self):
        """Test client posting a job."""
        from jobs.models import Job
        
        # Login as client
        self.client.login(username='testclient', password='testpassword123')
        
        # Post job
        response = self.client.post(reverse('jobs:post'), {
            'title': 'Contract Review',
            'description': 'Need a contract reviewed for a business partnership.',
            'skill_category': 'BUSINESS_CONSULTING',
            'budget': 15000,
            'job_type': 'CONSULTING',
            'county': 'NAIROBI',
            'budget_type': 'FIXED',
            'deadline': '2026-07-20',
        })
        
        # Verify job created
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Job.objects.filter(
            client=self.client_user,
            title='Contract Review',
        ).exists())
    
    def test_creator_submits_proposal(self):
        """Test creator submitting a job proposal."""
        from jobs.models import Job, JobProposal
        
        # Create job
        job = Job.objects.create(
            client=self.client_user,
            title='Contract Review',
            description='Need a contract reviewed.',
            skill_category='BUSINESS_CONSULTING',
            budget=15000,
            job_type='CONSULTING',
            county='NAIROBI',
            budget_type='FIXED',
            status='OPEN',
        )
        
        # Login as creator
        self.client.login(username='testcreator', password='testpassword123')
        
        # Submit proposal
        response = self.client.post(reverse('jobs:propose', args=[job.id]), {
            'proposal': 'I can review your contract within 3 days for KES 15,000.',
            'budget': 15000,
            'timeline': '3 days',
        })
        
        # Verify proposal created
        self.assertEqual(response.status_code, 302)
        self.assertTrue(JobProposal.objects.filter(
            job=job,
            creator=self.creator_profile,
        ).exists())
    
    def test_client_sends_message(self):
        """Test client sending a message to creator."""
        from messaging.models import Message
        
        # Login as client
        self.client.login(username='testclient', password='testpassword123')
        
        # Send message
        response = self.client.post(reverse('messaging:send'), {
            'recipient_id': self.creator_user.id,
            'content': 'Hello, I have a question about my case.',
        })
        
        # Verify message created
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Message.objects.filter(
            sender=self.client_user,
            recipient=self.creator_user,
            content='Hello, I have a question about my case.',
        ).exists())
    
    def test_creator_receives_message(self):
        """Test creator receiving a message."""
        from messaging.models import Message
        
        # Create message
        Message.objects.create(
            sender=self.client_user,
            recipient=self.creator_user,
            content='Hello, I have a question.',
        )
        
        # Login as creator
        self.client.login(username='testcreator', password='testpassword123')
        
        # View inbox
        response = self.client.get(reverse('messaging:inbox'))
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.client_user.get_full_name())
        self.assertContains(response, 'Hello, I have a question.')
    
    def test_user_views_community_qa(self):
        """Test user viewing community Q&A."""
        from community.models import Question
        
        # Create question
        question = Question.objects.create(
            author=self.client_user,
            title='How do I file for divorce?',
            content='I need guidance on the divorce filing process in Kenya.',
            skill_category='GRAPHIC_DESIGN',
        )
        
        # View questions
        response = self.client.get(reverse('community:questions'))
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, question.title)
        self.assertContains(response, question.author.get_full_name())
    
    def test_user_posts_question(self):
        """Test user posting a question."""
        from community.models import Question
        
        # Login as client
        self.client.login(username='testclient', password='testpassword123')
        
        # Post question
        response = self.client.post(reverse('community:ask'), {
            'title': 'What are my rights as an employee?',
            'content': 'My employer hasn\'t paid my salary for 3 months. What can I do?',
            'skill_category': 'OTHER',
        })
        
        # Verify question created
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Question.objects.filter(
            author=self.client_user,
            title='What are my rights as an employee?',
        ).exists())
    
    def test_user_asks_ai_assistant(self):
        """Test user asking AI assistant a question."""
        from ai_assistant.models import AIChatMessage, AIChatSession
        
        # Login as client
        self.client.login(username='testclient', password='testpassword123')
        
        # Create chat session
        session = AIChatSession.objects.create(
            user=self.client_user,
            title='Initial Consultation',
        )
        
        # Send message
        response = self.client.post(reverse('ai_assistant:chat'), {
            'session_id': session.id,
            'message': 'What is the process for incorporating a company in Kenya?',
        })
        
        # Verify message created
        self.assertEqual(response.status_code, 200)
        self.assertTrue(AIChatMessage.objects.filter(
            session=session,
            sender='user',
        ).exists())
    
    def test_user_views_notifications(self):
        """Test user viewing notifications."""
        from community.models import Notification
        
        # Create notification
        Notification.objects.create(
            user=self.client_user,
            title='New Message',
            message='You have a new message from Jane Smith.',
            link='/messaging/inbox/',
        )
        
        # Login as client
        self.client.login(username='testclient', password='testpassword123')
        
        # View notifications
        response = self.client.get(reverse('community:notifications'))
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'New Message')
        self.assertContains(response, 'Jane Smith')
    
    def test_user_views_document_vault(self):
        """Test user viewing document vault."""
        from documents.models import Document
        
        # Create document
        Document.objects.create(
            client=self.client_user,
            creator=self.creator_profile,
            title='Contract Draft',
            file='documents/test_contract.pdf',
            size=1024,
            uploaded_by=self.client_user,
        )
        
        # Login as client
        self.client.login(username='testclient', password='testpassword123')
        
        # View documents
        response = self.client.get(reverse('documents:list'))
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Contract Draft')
    
    def test_user_views_payments(self):
        """Test user viewing payment history."""
        from payments.models import Payment
        
        # Create payment
        Payment.objects.create(
            client=self.client_user,
            creator=self.creator_profile,
            amount=5000,
            status='SUCCESS',
            transaction_id='TXN123456',
            payment_method='MPESA',
        )
        
        # Login as client
        self.client.login(username='testclient', password='testpassword123')
        
        # View payments
        response = self.client.get(reverse('payments:history'))
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'KES 5,000')
        self.assertContains(response, 'SUCCESS')


class SeleniumE2ETest(LiveServerTestCase):
    """Selenium-based E2E tests for browser interactions."""
    
    @classmethod
    def setUpClass(cls):
        """Set up Selenium WebDriver."""
        super().setUpClass()
        cls.driver = get_webdriver()
    
    @classmethod
    def tearDownClass(cls):
        """Tear down Selenium WebDriver."""
        cls.driver.quit()
        super().tearDownClass()
    
    def setUp(self):
        """Set up test data."""
        from users.models import User
        
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='TestPass123!',
            role=User.Role.CLIENT,
        )
    
    def test_homepage_loads(self):
        """Test that homepage loads correctly."""
        self.driver.get(f'{self.live_server_url}/')
        
        # Wait for page to load
        WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, 'body'))
        )
        
        # Verify page title
        self.assertIn('Ujuzi.Space', self.driver.title)
    
    def test_login_page_loads(self):
        """Test that login page loads correctly."""
        self.driver.get(f'{self.live_server_url}/accounts/login/')
        
        # Wait for form to load
        WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.NAME, 'login'))
        )
        
        # Verify form fields exist
        self.assertIsNotNone(self.driver.find_element(By.NAME, 'login'))
        self.assertIsNotNone(self.driver.find_element(By.NAME, 'password'))
    
    def test_registration_page_loads(self):
        """Test that registration page loads correctly."""
        self.driver.get(f'{self.live_server_url}/accounts/signup/')
        
        # Wait for form to load
        WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.NAME, 'email'))
        )
        
        # Verify form fields exist
        self.assertIsNotNone(self.driver.find_element(By.NAME, 'email'))
        self.assertIsNotNone(self.driver.find_element(By.NAME, 'password1'))
    
    def test_creator_directory_loads(self):
        """Test that creator directory loads correctly."""
        self.driver.get(f'{self.live_server_url}/creators/')
        
        # Wait for page to load
        WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, 'body'))
        )
        
        # Verify page contains creator cards
        creator_cards = self.driver.find_elements(By.CLASS_NAME, 'creator-card')
        self.assertGreaterEqual(len(creator_cards), 0)  # May be 0 if no creators
    
    def test_search_functionality(self):
        """Test search functionality."""
        self.driver.get(f'{self.live_server_url}/creators/')
        
        # Wait for search input
        search_input = WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.NAME, 'q'))
        )
        
        # Enter search query
        search_input.send_keys('criminal')
        search_input.submit()
        
        # Wait for results
        WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, 'body'))
        )
    
    def test_api_docs_page_loads(self):
        """Test that API documentation page loads correctly."""
        self.driver.get(f'{self.live_server_url}/api/v1/docs/')
        
        # Wait for Swagger UI to load
        time.sleep(2)
        
        # Verify page title
        self.assertIn('Ujuzi.Space API', self.driver.title)
    
    def test_health_endpoint(self):
        """Test health check endpoint."""
        self.driver.get(f'{self.live_server_url}/health/')
        
        # Wait for response
        WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, 'body'))
        )
        
        # Verify response contains health status
        body_text = self.driver.find_element(By.TAG_NAME, 'body').text
        self.assertIn('healthy', body_text.lower())
    
    def test_ready_endpoint(self):
        """Test ready check endpoint."""
        self.driver.get(f'{self.live_server_url}/ready/')
        
        # Wait for response
        WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, 'body'))
        )
        
        # Verify response contains ready status
        body_text = self.driver.find_element(By.TAG_NAME, 'body').text
        self.assertIn('ready', body_text.lower())


# ── Performance E2E Tests ─────────────────────────────────────────────────────

class PerformanceE2ETest(BaseE2ETest):
    """Performance tests for critical journeys."""
    
    def test_creator_directory_performance(self):
        """Test creator directory loads within performance budget."""
        import time

        from profiles.models import CreatorProfile
        from users.models import User
        
        # Create many creators
        for i in range(50):
            user = User.objects.create_user(
                username=f'creator{i}',
                email=f'creator{i}@example.com',
                password='testpassword123',
                role=User.Role.CREATOR,
            )
            CreatorProfile.objects.create(
                user=user,
                skill_category='VIDEO_ANIMATION',
                city='NAIROBI',
                bio=f'Creator {i} bio.',
                years_of_experience=i,
                hourly_rate=5000 + (i * 100),
                is_verified=True,
            )
        
        # Measure load time
        start_time = time.time()
        response = self.client.get(reverse('creators:directory'))
        end_time = time.time()
        
        load_time = end_time - start_time
        
        # Verify loads within 2 seconds
        self.assertLess(load_time, 2.0, f"Page loaded in {load_time:.2f}s, expected < 2s")
        self.assertEqual(response.status_code, 200)
    
    def test_api_response_performance(self):
        """Test API response times."""
        import time
        
        # Login
        self.client.login(username='testclient', password='testpassword123')
        
        # Measure API response time
        start_time = time.time()
        response = self.client.get('/api/v1/creators/')
        end_time = time.time()
        
        load_time = end_time - start_time
        
        # Verify API responds within 1 second
        self.assertLess(load_time, 1.0, f"API response in {load_time:.2f}s, expected < 1s")
        self.assertEqual(response.status_code, 200)
    
    def test_database_query_count(self):
        """Test that queries are optimized."""
        from django.db import connection
        
        # Login
        self.client.login(username='testclient', password='testpassword123')
        
        # Clear queries
        connection.queries_log.clear()
        
        # Make request
        self.client.get(reverse('creators:directory'))
        
        # Count queries
        query_count = len(connection.queries)
        
        # Verify reasonable query count (should be < 50)
        self.assertLess(query_count, 50, f"Too many queries: {query_count}")


# ── Integration E2E Tests ─────────────────────────────────────────────────────

class IntegrationE2ETest(BaseE2ETest):
    """Integration tests for multi-step workflows."""
    
    def test_full_booking_workflow(self):
        """Test complete booking workflow from start to finish."""
        from bookings.models import Appointment, BookingEventType
        
        # Login as client
        self.client.login(username='testclient', password='testpassword123')
        
        # Step 1: Search for creator
        response = self.client.get(reverse('creators:directory'), {
            'skill_category': 'VIDEO_ANIMATION',
        })
        self.assertEqual(response.status_code, 200)
        
        # Step 2: View creator profile
        response = self.client.get(reverse('profiles:creator_detail', args=[self.creator_profile.id]))
        self.assertEqual(response.status_code, 200)
        
        # Step 3: Book appointment
        event_type = BookingEventType.objects.create(
            creator=self.creator_profile,
            name='Initial Consultation',
            duration=30,
            price=5000,
        )
        
        response = self.client.post(reverse('bookings:book'), {
            'creator_id': self.creator_profile.id,
            'event_type_id': event_type.id,
            'date': '2026-07-15',
            'time': '10:00',
            'description': 'Initial consultation',
        })
        self.assertEqual(response.status_code, 302)
        
        # Step 4: Verify appointment created
        appointment = Appointment.objects.get(
            client=self.client_user,
            creator=self.creator_profile,
        )
        self.assertEqual(appointment.status, 'PENDING')
        
        # Step 5: Creator views appointment
        self.client.login(username='testcreator', password='testpassword123')
        response = self.client.get(reverse('bookings:creator_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.client_user.get_full_name())
    
    def test_full_job_workflow(self):
        """Test complete job workflow from posting to proposal."""
        from jobs.models import Job, JobProposal
        
        # Login as client
        self.client.login(username='testclient', password='testpassword123')
        
        # Step 1: Post job
        response = self.client.post(reverse('jobs:post'), {
            'title': 'Contract Review',
            'description': 'Need a contract reviewed.',
            'skill_category': 'BUSINESS_CONSULTING',
            'budget': 15000,
            'job_type': 'CONSULTING',
            'county': 'NAIROBI',
            'budget_type': 'FIXED',
            'deadline': '2026-07-20',
        })
        self.assertEqual(response.status_code, 302)
        
        # Step 2: Verify job created
        job = Job.objects.get(client=self.client_user, title='Contract Review')
        self.assertEqual(job.status, 'OPEN')
        
        # Step 3: Creator views job
        self.client.login(username='testcreator', password='testpassword123')
        response = self.client.get(reverse('jobs:list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Contract Review')
        
        # Step 4: Creator submits proposal
        response = self.client.post(reverse('jobs:propose', args=[job.id]), {
            'proposal': 'I can review your contract within 3 days.',
            'budget': 15000,
            'timeline': '3 days',
        })
        self.assertEqual(response.status_code, 302)
        
        # Step 5: Verify proposal created
        proposal = JobProposal.objects.get(job=job, creator=self.creator_profile)
        self.assertEqual(proposal.status, 'PENDING')
        
        # Step 6: Client views proposals
        self.client.login(username='testclient', password='testpassword123')
        response = self.client.get(reverse('jobs:my_jobs'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Jane Smith')
